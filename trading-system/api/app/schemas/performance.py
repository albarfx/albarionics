"""
Performance Analytics Pydantic Schemas

Comprehensive schemas for performance analysis including:
- Performance metrics with risk-adjusted ratios
- Trade analysis and statistics
- Benchmark comparisons and relative performance
- Performance attribution analysis
- Dashboard and summary views
"""

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any
from uuid import UUID

from pydantic import BaseModel, Field, validator, model_validator

from app.models.performance import PerformancePeriod, BenchmarkType, TradeClassification


# Base schemas for common fields
class PerformanceBase(BaseModel):
    """Base schema for performance-related models"""
    
    class Config:
        orm_mode = True
        use_enum_values = True
        json_encoders = {
            Decimal: lambda v: float(v) if v is not None else None,
            datetime: lambda v: v.isoformat() if v is not None else None
        }


# Performance Metrics Schemas
class PerformanceMetricsBase(PerformanceBase):
    """Base performance metrics schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    period_type: PerformancePeriod
    start_date: datetime
    end_date: datetime
    
    @validator('end_date')
    def end_date_after_start_date(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v


class PerformanceMetricsCreate(PerformanceMetricsBase):
    """Schema for creating performance metrics"""
    # Basic return metrics
    total_return: Decimal = Field(..., description="Total return percentage")
    annualized_return: Decimal = Field(..., description="Annualized return")
    cumulative_return: Decimal = Field(..., description="Cumulative return")
    
    # Volatility metrics
    volatility: Decimal = Field(..., ge=0, description="Annualized volatility")
    downside_volatility: Decimal = Field(..., ge=0, description="Downside deviation")
    
    # Risk-adjusted ratios
    sharpe_ratio: Optional[Decimal] = Field(None, description="Sharpe ratio")
    sortino_ratio: Optional[Decimal] = Field(None, description="Sortino ratio")
    calmar_ratio: Optional[Decimal] = Field(None, description="Calmar ratio")
    information_ratio: Optional[Decimal] = Field(None, description="Information ratio")
    treynor_ratio: Optional[Decimal] = Field(None, description="Treynor ratio")
    
    # Drawdown metrics
    max_drawdown: Decimal = Field(..., le=0, description="Maximum drawdown (negative)")
    max_drawdown_duration: int = Field(..., ge=0, description="Days in max drawdown")
    current_drawdown: Decimal = Field(..., le=0, description="Current drawdown (negative)")
    
    # Win/Loss statistics
    win_rate: Decimal = Field(..., ge=0, le=100, description="Win rate percentage")
    profit_factor: Decimal = Field(..., ge=0, description="Profit factor")
    average_win: Decimal = Field(..., description="Average winning trade")
    average_loss: Decimal = Field(..., description="Average losing trade")
    largest_win: Decimal = Field(..., description="Largest winning trade")
    largest_loss: Decimal = Field(..., description="Largest losing trade")
    
    # Trade statistics
    total_trades: int = Field(..., ge=0, description="Total number of trades")
    winning_trades: int = Field(..., ge=0, description="Number of winning trades")
    losing_trades: int = Field(..., ge=0, description="Number of losing trades")
    
    # Portfolio metrics
    beta: Optional[Decimal] = Field(None, description="Beta vs benchmark")
    alpha: Optional[Decimal] = Field(None, description="Alpha vs benchmark")
    correlation: Optional[Decimal] = Field(None, ge=-1, le=1, description="Correlation with benchmark")
    tracking_error: Optional[Decimal] = Field(None, ge=0, description="Tracking error")
    
    # Additional metrics
    var_95: Optional[Decimal] = Field(None, description="95% Value at Risk")
    expected_shortfall_95: Optional[Decimal] = Field(None, description="95% Expected Shortfall")
    skewness: Optional[Decimal] = Field(None, description="Return distribution skewness")
    kurtosis: Optional[Decimal] = Field(None, description="Return distribution kurtosis")
    
    # Calculation metadata
    risk_free_rate: Optional[Decimal] = Field(None, ge=0, description="Risk-free rate used")
    benchmark_return: Optional[Decimal] = Field(None, description="Benchmark return")
    
    @validator('winning_trades', 'losing_trades')
    def validate_trade_counts(cls, v, values):
        if 'total_trades' in values and v > values['total_trades']:
            raise ValueError('Trade count cannot exceed total trades')
        return v
    
    @model_validator(mode='after')
    def validate_trade_consistency(self):
        total = self.total_trades
        winning = self.winning_trades
        losing = self.losing_trades
        
        if total != winning + losing:
            raise ValueError('Total trades must equal winning + losing trades')
        
        return self


class PerformanceMetricsResponse(PerformanceMetricsCreate):
    """Schema for performance metrics response"""
    id: UUID
    calculation_timestamp: datetime


# Trade Analysis Schemas
class TradeAnalysisBase(PerformanceBase):
    """Base trade analysis schema"""
    trade_id: UUID
    account_id: UUID
    strategy_id: Optional[UUID] = None
    classification: TradeClassification


class TradeAnalysisCreate(TradeAnalysisBase):
    """Schema for creating trade analysis"""
    # P&L analysis
    gross_pnl: Decimal = Field(..., description="Gross P&L")
    net_pnl: Decimal = Field(..., description="Net P&L after costs")
    commission: Decimal = Field(..., ge=0, description="Commission paid")
    swap: Decimal = Field(..., description="Swap/rollover costs")
    
    # Return analysis
    return_pct: Decimal = Field(..., description="Return percentage")
    return_annualized: Decimal = Field(..., description="Annualized return")
    
    # Risk metrics
    max_adverse_excursion: Decimal = Field(..., le=0, description="Maximum adverse excursion")
    max_favorable_excursion: Decimal = Field(..., ge=0, description="Maximum favorable excursion")
    risk_reward_ratio: Decimal = Field(..., description="Risk/reward ratio")
    
    # Timing analysis
    holding_period_hours: Decimal = Field(..., ge=0, description="Holding period in hours")
    entry_efficiency: Decimal = Field(..., ge=0, le=1, description="Entry timing efficiency")
    exit_efficiency: Decimal = Field(..., ge=0, le=1, description="Exit timing efficiency")
    
    # Market conditions
    market_volatility: Optional[Decimal] = Field(None, ge=0, description="Market volatility during trade")
    market_trend: Optional[str] = Field(None, description="Market trend (up/down/sideways)")
    
    # Performance attribution
    alpha_contribution: Optional[Decimal] = Field(None, description="Alpha contribution")
    beta_contribution: Optional[Decimal] = Field(None, description="Beta contribution")


class TradeAnalysisResponse(TradeAnalysisCreate):
    """Schema for trade analysis response"""
    id: UUID
    analysis_timestamp: datetime


# Benchmark Data Schemas
class BenchmarkDataBase(PerformanceBase):
    """Base benchmark data schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Benchmark name")
    symbol: str = Field(..., min_length=1, max_length=20, description="Benchmark symbol")
    benchmark_type: BenchmarkType
    description: Optional[str] = Field(None, description="Benchmark description")


class BenchmarkDataCreate(BenchmarkDataBase):
    """Schema for creating benchmark data"""
    date: datetime = Field(..., description="Date of the data point")
    price: Decimal = Field(..., gt=0, description="Benchmark price/level")
    return_1d: Decimal = Field(..., description="1-day return")
    return_1w: Optional[Decimal] = Field(None, description="1-week return")
    return_1m: Optional[Decimal] = Field(None, description="1-month return")
    return_3m: Optional[Decimal] = Field(None, description="3-month return")
    return_1y: Optional[Decimal] = Field(None, description="1-year return")
    
    # Benchmark metrics
    volatility: Optional[Decimal] = Field(None, ge=0, description="Benchmark volatility")
    sharpe_ratio: Optional[Decimal] = Field(None, description="Benchmark Sharpe ratio")
    max_drawdown: Optional[Decimal] = Field(None, le=0, description="Benchmark max drawdown")
    
    # Data metadata
    data_source: Optional[str] = Field(None, max_length=50, description="Data source")


class BenchmarkDataResponse(BenchmarkDataCreate):
    """Schema for benchmark data response"""
    id: UUID
    last_updated: datetime


# Performance Comparison Schemas
class PerformanceComparisonBase(PerformanceBase):
    """Base performance comparison schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    benchmark_id: UUID
    period_type: PerformancePeriod
    start_date: datetime
    end_date: datetime


class PerformanceComparisonCreate(PerformanceComparisonBase):
    """Schema for creating performance comparison"""
    # Return comparison
    portfolio_return: Decimal = Field(..., description="Portfolio return")
    benchmark_return: Decimal = Field(..., description="Benchmark return")
    excess_return: Decimal = Field(..., description="Excess return")
    
    # Risk comparison
    portfolio_volatility: Decimal = Field(..., ge=0, description="Portfolio volatility")
    benchmark_volatility: Decimal = Field(..., ge=0, description="Benchmark volatility")
    tracking_error: Decimal = Field(..., ge=0, description="Tracking error")
    
    # Risk-adjusted metrics
    information_ratio: Decimal = Field(..., description="Information ratio")
    beta: Decimal = Field(..., description="Beta vs benchmark")
    alpha: Decimal = Field(..., description="Alpha vs benchmark")
    correlation: Decimal = Field(..., ge=-1, le=1, description="Correlation")
    
    # Relative performance
    outperformance_days: int = Field(..., ge=0, description="Days of outperformance")
    total_days: int = Field(..., gt=0, description="Total comparison days")
    outperformance_ratio: Decimal = Field(..., ge=0, le=1, description="Outperformance ratio")
    
    # Drawdown comparison
    portfolio_max_drawdown: Decimal = Field(..., le=0, description="Portfolio max drawdown")
    benchmark_max_drawdown: Decimal = Field(..., le=0, description="Benchmark max drawdown")
    relative_drawdown: Decimal = Field(..., description="Relative drawdown")
    
    @validator('outperformance_days')
    def validate_outperformance_days(cls, v, values):
        if 'total_days' in values and v > values['total_days']:
            raise ValueError('Outperformance days cannot exceed total days')
        return v


class PerformanceComparisonResponse(PerformanceComparisonCreate):
    """Schema for performance comparison response"""
    id: UUID
    comparison_timestamp: datetime
    benchmark: BenchmarkDataResponse


# Performance Attribution Schemas
class PerformanceAttributionBase(PerformanceBase):
    """Base performance attribution schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    period_type: PerformancePeriod
    start_date: datetime
    end_date: datetime


class PerformanceAttributionCreate(PerformanceAttributionBase):
    """Schema for creating performance attribution"""
    # Total performance breakdown
    total_return: Decimal = Field(..., description="Total portfolio return")
    
    # Asset allocation attribution
    allocation_effect: Decimal = Field(..., description="Asset allocation effect")
    selection_effect: Decimal = Field(..., description="Security selection effect")
    interaction_effect: Decimal = Field(..., description="Interaction effect")
    
    # Factor attribution
    market_return: Decimal = Field(..., description="Market return contribution")
    sector_allocation: Decimal = Field(..., description="Sector allocation effect")
    security_selection: Decimal = Field(..., description="Security selection effect")
    currency_effect: Optional[Decimal] = Field(None, description="Currency effect")
    
    # Risk factor attribution
    systematic_risk: Decimal = Field(..., description="Systematic risk contribution")
    idiosyncratic_risk: Decimal = Field(..., description="Idiosyncratic risk")
    
    # Detailed attribution by asset
    attribution_details: Optional[Dict[str, Any]] = Field(None, description="Detailed attribution breakdown")


class PerformanceAttributionResponse(PerformanceAttributionCreate):
    """Schema for performance attribution response"""
    id: UUID
    attribution_timestamp: datetime


# Performance Summary Schemas
class PerformanceSummaryBase(PerformanceBase):
    """Base performance summary schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    summary_date: datetime


class PerformanceSummaryCreate(PerformanceSummaryBase):
    """Schema for creating performance summary"""
    # Key performance indicators
    total_pnl: Decimal = Field(..., description="Total P&L")
    total_return_pct: Decimal = Field(..., description="Total return percentage")
    sharpe_ratio: Optional[Decimal] = Field(None, description="Sharpe ratio")
    max_drawdown: Decimal = Field(..., le=0, description="Maximum drawdown")
    win_rate: Decimal = Field(..., ge=0, le=100, description="Win rate")
    
    # Period returns
    return_1d: Optional[Decimal] = Field(None, description="1-day return")
    return_1w: Optional[Decimal] = Field(None, description="1-week return")
    return_1m: Optional[Decimal] = Field(None, description="1-month return")
    return_3m: Optional[Decimal] = Field(None, description="3-month return")
    return_6m: Optional[Decimal] = Field(None, description="6-month return")
    return_1y: Optional[Decimal] = Field(None, description="1-year return")
    return_ytd: Optional[Decimal] = Field(None, description="Year-to-date return")
    return_inception: Optional[Decimal] = Field(None, description="Inception return")
    
    # Trade statistics
    total_trades: int = Field(..., ge=0, description="Total trades")
    winning_trades: int = Field(..., ge=0, description="Winning trades")
    losing_trades: int = Field(..., ge=0, description="Losing trades")
    average_trade: Decimal = Field(..., description="Average trade P&L")
    
    # Risk metrics
    volatility: Decimal = Field(..., ge=0, description="Volatility")
    var_95: Optional[Decimal] = Field(None, description="95% VaR")
    current_drawdown: Decimal = Field(..., le=0, description="Current drawdown")
    
    # Benchmark comparison
    benchmark_excess_return: Optional[Decimal] = Field(None, description="Excess vs benchmark")
    information_ratio: Optional[Decimal] = Field(None, description="Information ratio")


class PerformanceSummaryResponse(PerformanceSummaryCreate):
    """Schema for performance summary response"""
    id: UUID
    last_updated: datetime


# Dashboard and Aggregation Schemas
class PerformanceDashboard(PerformanceBase):
    """Comprehensive performance dashboard schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    
    # Latest performance metrics
    latest_metrics: Optional[PerformanceMetricsResponse] = None
    
    # Performance summary
    performance_summary: Optional[PerformanceSummaryResponse] = None
    
    # Recent trade analyses
    recent_trades: List[TradeAnalysisResponse] = Field(default_factory=list)
    
    # Benchmark comparisons
    benchmark_comparisons: List[PerformanceComparisonResponse] = Field(default_factory=list)
    
    # Performance attribution
    latest_attribution: Optional[PerformanceAttributionResponse] = None
    
    # Dashboard metadata
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class PerformanceReport(PerformanceBase):
    """Comprehensive performance report schema"""
    account_id: UUID
    strategy_id: Optional[UUID] = None
    report_period: PerformancePeriod
    start_date: datetime
    end_date: datetime
    
    # Executive summary
    executive_summary: Dict[str, Any] = Field(..., description="Executive summary metrics")
    
    # Detailed metrics
    performance_metrics: PerformanceMetricsResponse
    
    # Trade analysis
    trade_statistics: Dict[str, Any] = Field(..., description="Trade analysis statistics")
    top_trades: List[TradeAnalysisResponse] = Field(default_factory=list)
    worst_trades: List[TradeAnalysisResponse] = Field(default_factory=list)
    
    # Risk analysis
    risk_metrics: Dict[str, Any] = Field(..., description="Risk analysis metrics")
    
    # Benchmark analysis
    benchmark_analysis: List[PerformanceComparisonResponse] = Field(default_factory=list)
    
    # Performance attribution
    attribution_analysis: Optional[PerformanceAttributionResponse] = None
    
    # Report metadata
    generated_timestamp: datetime = Field(default_factory=datetime.utcnow)
    report_version: str = Field(default="1.0", description="Report version")


# Batch Processing Schemas
class BatchPerformanceRequest(PerformanceBase):
    """Schema for batch performance calculation requests"""
    account_ids: List[UUID] = Field(..., min_items=1, max_items=100, description="Account IDs to process")
    strategy_ids: Optional[List[UUID]] = Field(None, description="Optional strategy IDs")
    period_types: List[PerformancePeriod] = Field(..., min_items=1, description="Performance periods to calculate")
    start_date: datetime = Field(..., description="Analysis start date")
    end_date: datetime = Field(..., description="Analysis end date")
    include_attribution: bool = Field(default=False, description="Include performance attribution")
    include_trade_analysis: bool = Field(default=True, description="Include trade analysis")
    
    @validator('end_date')
    def end_date_after_start_date(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v


class BatchPerformanceStatus(PerformanceBase):
    """Schema for batch performance processing status"""
    batch_id: Optional[UUID] = None
    total_items: int = Field(..., ge=0, description="Total items to process")
    completed_items: int = Field(..., ge=0, description="Completed items")
    failed_items: int = Field(..., ge=0, description="Failed items")
    success_rate: float = Field(..., ge=0, le=100, description="Success rate percentage")
    results: List[UUID] = Field(default_factory=list, description="Result IDs")
    processing_time_seconds: float = Field(..., ge=0, description="Processing time in seconds")
    status: str = Field(..., description="Processing status")
    error_details: Optional[List[str]] = Field(None, description="Error details if any")


# Query and Filter Schemas
class PerformanceQuery(PerformanceBase):
    """Schema for performance data queries"""
    account_id: Optional[UUID] = None
    strategy_id: Optional[UUID] = None
    period_type: Optional[PerformancePeriod] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    min_return: Optional[Decimal] = None
    max_return: Optional[Decimal] = None
    min_sharpe_ratio: Optional[Decimal] = None
    max_drawdown_threshold: Optional[Decimal] = None
    
    # Pagination
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum number of records to return")
    
    # Sorting
    sort_by: str = Field(default="calculation_timestamp", description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$", description="Sort order")


class TradeAnalysisQuery(PerformanceBase):
    """Schema for trade analysis queries"""
    account_id: Optional[UUID] = None
    strategy_id: Optional[UUID] = None
    classification: Optional[TradeClassification] = None
    min_pnl: Optional[Decimal] = None
    max_pnl: Optional[Decimal] = None
    min_return: Optional[Decimal] = None
    max_return: Optional[Decimal] = None
    min_holding_hours: Optional[Decimal] = None
    max_holding_hours: Optional[Decimal] = None
    
    # Pagination
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum number of records to return")
    
    # Sorting
    sort_by: str = Field(default="analysis_timestamp", description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$", description="Sort order")


# Health Check Schema
class PerformanceHealthResponse(PerformanceBase):
    """Schema for performance service health check response"""
    status: str = Field(..., description="Service status")
    database_connected: bool = Field(..., description="Database connection status")
    total_performance_metrics: int = Field(..., ge=0, description="Total performance metrics count")
    total_trade_analyses: int = Field(..., ge=0, description="Total trade analyses count")
    total_benchmark_comparisons: int = Field(..., ge=0, description="Total benchmark comparisons count")
    cache_status: str = Field(..., description="Cache status")
    last_calculation: Optional[datetime] = Field(None, description="Last calculation timestamp")
    uptime_seconds: int = Field(..., ge=0, description="Service uptime in seconds")
