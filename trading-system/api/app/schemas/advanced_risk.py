"""
Advanced Risk Management Schemas

This module defines Pydantic schemas for advanced risk management features including
VaR calculations, correlation analysis, stress testing, and portfolio risk analytics.
"""

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List, Dict, Any, Union
from uuid import UUID
from pydantic import BaseModel, Field, validator
from enum import Enum

from app.schemas.common import ListResponse


# Enums
class VaRMethodEnum(str, Enum):
    HISTORICAL = "historical"
    MONTE_CARLO = "monte_carlo"
    PARAMETRIC = "parametric"
    CORNISH_FISHER = "cornish_fisher"


class StressTestTypeEnum(str, Enum):
    HISTORICAL = "historical"
    HYPOTHETICAL = "hypothetical"
    MONTE_CARLO = "monte_carlo"
    CORRELATION_BREAKDOWN = "correlation_breakdown"
    LIQUIDITY_STRESS = "liquidity_stress"


class RiskHorizonEnum(str, Enum):
    INTRADAY = "intraday"
    ONE_DAY = "1d"
    FIVE_DAY = "5d"
    TEN_DAY = "10d"
    TWENTY_DAY = "20d"
    MONTHLY = "1m"
    QUARTERLY = "3m"


# VaR Calculation Schemas
class VaRCalculationBase(BaseModel):
    """Base VaR calculation schema"""
    account_id: str = Field(..., description="Account identifier")
    portfolio_id: Optional[UUID] = Field(None, description="Portfolio/Strategy ID")
    method: VaRMethodEnum = Field(..., description="VaR calculation method")
    confidence_level: Decimal = Field(..., ge=0.9, le=0.999, description="Confidence level (0.95, 0.99, etc.)")
    time_horizon: RiskHorizonEnum = Field(..., description="Risk time horizon")
    lookback_days: int = Field(default=252, ge=30, le=1000, description="Historical lookback period")
    
    # Portfolio context
    portfolio_value: Decimal = Field(..., gt=0, description="Portfolio value")
    currency: str = Field(default="USD", description="Base currency")
    
    # Monte Carlo specific
    simulation_runs: Optional[int] = Field(None, ge=1000, le=100000, description="Monte Carlo simulation runs")
    random_seed: Optional[int] = Field(None, description="Random seed for reproducibility")

    @validator('confidence_level')
    def validate_confidence_level(cls, v):
        if v not in [Decimal('0.90'), Decimal('0.95'), Decimal('0.99'), Decimal('0.995'), Decimal('0.999')]:
            raise ValueError("Confidence level must be one of: 0.90, 0.95, 0.99, 0.995, 0.999")
        return v


class VaRCalculationCreate(VaRCalculationBase):
    """Schema for creating VaR calculation"""
    pass


class VaRCalculationResponse(VaRCalculationBase):
    """Schema for VaR calculation responses"""
    id: UUID
    
    # VaR results
    var_amount: Decimal
    var_percentage: Decimal
    expected_shortfall: Optional[Decimal] = None
    
    # Statistical details
    volatility: Optional[Decimal] = None
    skewness: Optional[Decimal] = None
    kurtosis: Optional[Decimal] = None
    worst_case_scenario: Optional[Decimal] = None
    
    # Validation metrics
    kupiec_test_pvalue: Optional[Decimal] = None
    violation_ratio: Optional[Decimal] = None
    
    # Metadata
    calculation_time: datetime
    data_start_date: date
    data_end_date: date
    created_at: datetime

    class Config:
        from_attributes = True


class ComponentVaRResponse(BaseModel):
    """Schema for component VaR responses"""
    id: UUID
    var_calculation_id: UUID
    symbol: str
    position_id: Optional[str] = None
    asset_class: Optional[str] = None
    
    # Risk contribution
    component_var: Decimal
    marginal_var: Decimal
    incremental_var: Decimal
    
    # Position details
    position_value: Decimal
    weight: Decimal
    
    # Risk metrics
    standalone_var: Decimal
    diversification_benefit: Decimal
    correlation_contribution: Decimal
    
    created_at: datetime

    class Config:
        from_attributes = True


class VaRCalculationListResponse(ListResponse[VaRCalculationResponse]):
    """Paginated response for VaR calculation lists"""
    pass


# Correlation Analysis Schemas
class CorrelationMatrixBase(BaseModel):
    """Base correlation matrix schema"""
    account_id: str = Field(..., description="Account identifier")
    lookback_days: int = Field(default=60, ge=20, le=252, description="Lookback period for correlation")
    frequency: str = Field(default="daily", description="Data frequency")
    symbols: List[str] = Field(..., min_items=2, description="Symbols for correlation matrix")

    @validator('symbols')
    def validate_symbols(cls, v):
        if len(v) < 2:
            raise ValueError("At least 2 symbols required for correlation matrix")
        return [symbol.upper() for symbol in v]

    @validator('frequency')
    def validate_frequency(cls, v):
        if v not in ['daily', 'weekly', 'monthly']:
            raise ValueError("Frequency must be one of: daily, weekly, monthly")
        return v


class CorrelationMatrixCreate(CorrelationMatrixBase):
    """Schema for creating correlation matrix"""
    pass


class CorrelationMatrixResponse(CorrelationMatrixBase):
    """Schema for correlation matrix responses"""
    id: UUID
    calculation_date: date
    
    # Matrix data
    correlation_data: Dict[str, Dict[str, float]] = Field(..., description="Correlation matrix")
    eigenvalues: Optional[List[float]] = Field(None, description="Principal component eigenvalues")
    eigenvectors: Optional[Dict[str, List[float]]] = Field(None, description="Principal component eigenvectors")
    
    # Matrix statistics
    avg_correlation: Decimal
    max_correlation: Decimal
    min_correlation: Decimal
    condition_number: Optional[Decimal] = None
    
    # Risk metrics
    portfolio_variance: Optional[Decimal] = None
    diversification_ratio: Optional[Decimal] = None
    effective_assets: Optional[Decimal] = None
    
    # Metadata
    data_start_date: date
    data_end_date: date
    created_at: datetime

    class Config:
        from_attributes = True


class CorrelationChangeResponse(BaseModel):
    """Schema for correlation change responses"""
    id: UUID
    correlation_matrix_id: UUID
    symbol_1: str
    symbol_2: str
    
    # Correlation change
    previous_correlation: Decimal
    current_correlation: Decimal
    correlation_change: Decimal
    change_percentage: Decimal
    
    # Significance
    is_significant: bool
    significance_threshold: Decimal
    
    # Risk impact
    portfolio_impact: Optional[Decimal] = None
    var_impact: Optional[Decimal] = None
    
    detection_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class CorrelationMatrixListResponse(ListResponse[CorrelationMatrixResponse]):
    """Paginated response for correlation matrix lists"""
    pass


# Stress Testing Schemas
class StressTestBase(BaseModel):
    """Base stress test schema"""
    account_id: str = Field(..., description="Account identifier")
    portfolio_id: Optional[UUID] = Field(None, description="Portfolio/Strategy ID")
    test_name: str = Field(..., min_length=1, max_length=100, description="Stress test name")
    test_type: StressTestTypeEnum = Field(..., description="Stress test type")
    description: Optional[str] = Field(None, description="Test description")
    
    # Scenario definition
    scenario_parameters: Dict[str, Any] = Field(..., description="Stress scenario parameters")
    historical_period: Optional[str] = Field(None, description="Historical period reference")
    
    # Portfolio context
    portfolio_value: Decimal = Field(..., gt=0, description="Portfolio value at test time")
    positions: Dict[str, Any] = Field(..., description="Position details")


class StressTestCreate(StressTestBase):
    """Schema for creating stress test"""
    created_by: Optional[str] = Field(None, description="Test creator")


class StressTestResponse(StressTestBase):
    """Schema for stress test responses"""
    id: UUID
    
    # Results
    stressed_portfolio_value: Decimal
    total_loss: Decimal
    loss_percentage: Decimal
    
    # Risk metrics
    stressed_var: Optional[Decimal] = None
    tail_expectation: Optional[Decimal] = None
    recovery_time_estimate: Optional[int] = None
    
    # Execution details
    execution_time: datetime
    computation_time_ms: Optional[int] = None
    
    # Metadata
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


class StressTestResultResponse(BaseModel):
    """Schema for detailed stress test results"""
    id: UUID
    stress_test_id: UUID
    symbol: str
    position_id: Optional[str] = None
    asset_class: Optional[str] = None
    
    # Pre-stress values
    original_value: Decimal
    original_price: Decimal
    position_size: Decimal
    
    # Stress impact
    price_shock: Decimal
    stressed_price: Decimal
    stressed_value: Decimal
    
    # Loss calculation
    position_loss: Decimal
    loss_percentage: Decimal
    contribution_to_total: Decimal
    
    # Risk metrics
    liquidity_impact: Optional[Decimal] = None
    correlation_impact: Optional[Decimal] = None
    
    created_at: datetime

    class Config:
        from_attributes = True


class StressTestListResponse(ListResponse[StressTestResponse]):
    """Paginated response for stress test lists"""
    pass


# Risk Scenario Schemas
class RiskScenarioBase(BaseModel):
    """Base risk scenario schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Scenario name")
    category: str = Field(..., min_length=1, max_length=50, description="Scenario category")
    description: Optional[str] = Field(None, description="Scenario description")
    
    # Scenario parameters
    asset_shocks: Dict[str, float] = Field(..., description="Asset-specific price shocks")
    correlation_changes: Optional[Dict[str, Any]] = Field(None, description="Correlation matrix changes")
    volatility_multipliers: Optional[Dict[str, float]] = Field(None, description="Volatility scaling factors")
    
    # Historical context
    historical_period: Optional[str] = Field(None, description="Historical period reference")
    historical_start_date: Optional[date] = Field(None, description="Historical start date")
    historical_end_date: Optional[date] = Field(None, description="Historical end date")
    
    # Scenario characteristics
    severity_level: int = Field(default=3, ge=1, le=5, description="Severity level (1-5)")
    probability_estimate: Optional[Decimal] = Field(None, ge=0, le=1, description="Subjective probability")
    expected_duration_days: Optional[int] = Field(None, ge=1, description="Expected duration in days")

    @validator('asset_shocks')
    def validate_asset_shocks(cls, v):
        for symbol, shock in v.items():
            if not isinstance(shock, (int, float)) or shock < -1 or shock > 1:
                raise ValueError(f"Asset shock for {symbol} must be between -1 and 1")
        return v


class RiskScenarioCreate(RiskScenarioBase):
    """Schema for creating risk scenario"""
    created_by: Optional[str] = Field(None, description="Scenario creator")


class RiskScenarioUpdate(BaseModel):
    """Schema for updating risk scenario"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    category: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = None
    asset_shocks: Optional[Dict[str, float]] = None
    correlation_changes: Optional[Dict[str, Any]] = None
    volatility_multipliers: Optional[Dict[str, float]] = None
    severity_level: Optional[int] = Field(None, ge=1, le=5)
    probability_estimate: Optional[Decimal] = Field(None, ge=0, le=1)
    expected_duration_days: Optional[int] = Field(None, ge=1)
    is_active: Optional[bool] = None


class RiskScenarioResponse(RiskScenarioBase):
    """Schema for risk scenario responses"""
    id: UUID
    
    # Usage tracking
    usage_count: int = 0
    last_used: Optional[datetime] = None
    
    # Metadata
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


class RiskScenarioListResponse(ListResponse[RiskScenarioResponse]):
    """Paginated response for risk scenario lists"""
    pass


# Portfolio Risk Metrics Schemas
class PortfolioRiskMetricsBase(BaseModel):
    """Base portfolio risk metrics schema"""
    account_id: str = Field(..., description="Account identifier")
    portfolio_id: Optional[UUID] = Field(None, description="Portfolio/Strategy ID")
    portfolio_value: Decimal = Field(..., gt=0, description="Portfolio value")
    currency: str = Field(default="USD", description="Base currency")
    lookback_days: int = Field(default=252, ge=30, le=1000, description="Lookback period")


class PortfolioRiskMetricsResponse(PortfolioRiskMetricsBase):
    """Schema for portfolio risk metrics responses"""
    id: UUID
    calculation_date: datetime
    
    # Basic risk metrics
    portfolio_volatility: Decimal
    portfolio_beta: Optional[Decimal] = None
    tracking_error: Optional[Decimal] = None
    information_ratio: Optional[Decimal] = None
    
    # VaR metrics
    var_1d_95: Optional[Decimal] = None
    var_1d_99: Optional[Decimal] = None
    var_10d_95: Optional[Decimal] = None
    var_10d_99: Optional[Decimal] = None
    
    # Expected Shortfall
    es_1d_95: Optional[Decimal] = None
    es_1d_99: Optional[Decimal] = None
    
    # Concentration metrics
    herfindahl_index: Decimal
    effective_positions: Decimal
    largest_position_weight: Decimal
    top_5_concentration: Decimal
    
    # Diversification metrics
    diversification_ratio: Decimal
    correlation_adjusted_var: Optional[Decimal] = None
    diversification_benefit: Decimal
    
    # Tail risk metrics
    skewness: Optional[Decimal] = None
    kurtosis: Optional[Decimal] = None
    tail_ratio: Optional[Decimal] = None
    
    # Liquidity metrics
    avg_bid_ask_spread: Optional[Decimal] = None
    liquidity_score: Optional[Decimal] = None
    days_to_liquidate: Optional[Decimal] = None
    
    # Performance attribution
    systematic_risk: Optional[Decimal] = None
    idiosyncratic_risk: Optional[Decimal] = None
    factor_exposures: Optional[Dict[str, float]] = None
    
    created_at: datetime

    class Config:
        from_attributes = True


class PortfolioRiskMetricsListResponse(ListResponse[PortfolioRiskMetricsResponse]):
    """Paginated response for portfolio risk metrics lists"""
    pass


# Advanced Risk Analytics Schemas
class RiskAnalyticsRequest(BaseModel):
    """Schema for comprehensive risk analytics requests"""
    account_id: str = Field(..., description="Account identifier")
    portfolio_id: Optional[UUID] = Field(None, description="Portfolio/Strategy ID")
    analysis_type: str = Field(..., description="Type of risk analysis")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Analysis parameters")
    
    # Time parameters
    start_date: Optional[date] = Field(None, description="Analysis start date")
    end_date: Optional[date] = Field(None, description="Analysis end date")
    lookback_days: int = Field(default=252, ge=30, le=1000, description="Lookback period")

    @validator('analysis_type')
    def validate_analysis_type(cls, v):
        valid_types = [
            'var_analysis', 'correlation_analysis', 'stress_test', 
            'portfolio_optimization', 'risk_attribution', 'scenario_analysis'
        ]
        if v not in valid_types:
            raise ValueError(f"Analysis type must be one of: {', '.join(valid_types)}")
        return v


class RiskAnalyticsResponse(BaseModel):
    """Schema for risk analytics responses"""
    analysis_id: UUID
    account_id: str
    analysis_type: str
    
    # Results
    results: Dict[str, Any] = Field(..., description="Analysis results")
    summary: Dict[str, Any] = Field(..., description="Summary statistics")
    recommendations: List[str] = Field(default_factory=list, description="Risk recommendations")
    
    # Execution details
    execution_time: datetime
    computation_time_ms: int
    data_quality_score: Optional[Decimal] = Field(None, ge=0, le=100, description="Data quality score")
    
    # Metadata
    created_at: datetime

    class Config:
        from_attributes = True


# Risk Dashboard Schemas
class RiskDashboard(BaseModel):
    """Schema for comprehensive risk dashboard"""
    account_id: str
    dashboard_date: datetime
    
    # Portfolio overview
    total_portfolio_value: Decimal
    currency: str
    
    # Current risk metrics
    current_var_1d: Optional[Decimal] = None
    current_var_10d: Optional[Decimal] = None
    portfolio_volatility: Optional[Decimal] = None
    max_drawdown: Optional[Decimal] = None
    
    # Risk limits status
    risk_limit_utilization: Dict[str, Decimal] = Field(default_factory=dict)
    active_risk_alerts: int = 0
    
    # Concentration analysis
    top_positions: List[Dict[str, Any]] = Field(default_factory=list)
    sector_concentration: Dict[str, Decimal] = Field(default_factory=dict)
    currency_exposure: Dict[str, Decimal] = Field(default_factory=dict)
    
    # Recent stress tests
    recent_stress_tests: List[StressTestResponse] = Field(default_factory=list)
    worst_case_scenario_loss: Optional[Decimal] = None
    
    # Correlation insights
    highest_correlations: List[Dict[str, Any]] = Field(default_factory=list)
    correlation_changes: List[CorrelationChangeResponse] = Field(default_factory=list)
    
    # Performance metrics
    sharpe_ratio: Optional[Decimal] = None
    sortino_ratio: Optional[Decimal] = None
    information_ratio: Optional[Decimal] = None
    
    # Risk recommendations
    risk_recommendations: List[str] = Field(default_factory=list)
    action_items: List[str] = Field(default_factory=list)

    class Config:
        from_attributes = True


# Batch Processing Schemas
class BatchVaRRequest(BaseModel):
    """Schema for batch VaR calculation requests"""
    account_ids: List[str] = Field(..., min_items=1, description="Account identifiers")
    methods: List[VaRMethodEnum] = Field(..., min_items=1, description="VaR methods to calculate")
    confidence_levels: List[Decimal] = Field(..., min_items=1, description="Confidence levels")
    time_horizons: List[RiskHorizonEnum] = Field(..., min_items=1, description="Time horizons")
    
    # Common parameters
    lookback_days: int = Field(default=252, ge=30, le=1000)
    simulation_runs: Optional[int] = Field(None, ge=1000, le=100000)
    
    # Execution options
    priority: str = Field(default="normal", description="Processing priority")
    notification_email: Optional[str] = Field(None, description="Completion notification email")

    @validator('priority')
    def validate_priority(cls, v):
        if v not in ['low', 'normal', 'high', 'urgent']:
            raise ValueError("Priority must be one of: low, normal, high, urgent")
        return v


class BatchProcessingStatus(BaseModel):
    """Schema for batch processing status"""
    batch_id: UUID
    status: str  # pending, running, completed, failed
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    progress_percentage: Decimal
    
    # Timing
    started_at: datetime
    estimated_completion: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Results
    results_available: bool = False
    download_url: Optional[str] = None
    error_summary: Optional[str] = None

    class Config:
        from_attributes = True
