"""
Strategy Framework Schemas

This module defines Pydantic schemas for the trading strategy framework,
including request/response models for strategies, signals, backtests, and performance metrics.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List, Dict, Any, Union
from uuid import UUID
from pydantic import BaseModel, Field, validator
from enum import Enum

from app.schemas.common import ListResponse


# Enums
class StrategyStatusEnum(str, Enum):
    INACTIVE = "inactive"
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class SignalTypeEnum(str, Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    CLOSE_LONG = "close_long"
    CLOSE_SHORT = "close_short"


class SignalStrengthEnum(str, Enum):
    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"
    VERY_STRONG = "very_strong"


class BacktestStatusEnum(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PeriodTypeEnum(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


# Base Schemas
class StrategyBase(BaseModel):
    """Base strategy schema with common fields"""
    name: str = Field(..., min_length=1, max_length=100, description="Strategy name")
    description: Optional[str] = Field(None, description="Strategy description")
    strategy_type: str = Field(..., min_length=1, max_length=50, description="Strategy type")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Strategy parameters")
    symbols: List[str] = Field(default_factory=list, description="Trading symbols")
    timeframes: List[str] = Field(default_factory=list, description="Trading timeframes")
    
    # Execution Settings
    max_positions: int = Field(default=10, ge=1, le=100, description="Maximum positions")
    position_size_method: str = Field(default="fixed_percent", description="Position sizing method")
    position_size_value: Decimal = Field(default=Decimal("0.02"), ge=0, le=1, description="Position size value")
    
    # Risk Management
    max_daily_loss: Optional[Decimal] = Field(None, description="Maximum daily loss")
    max_drawdown: Optional[Decimal] = Field(None, ge=0, le=1, description="Maximum drawdown percentage")
    stop_loss_pct: Optional[Decimal] = Field(None, ge=0, le=1, description="Stop loss percentage")
    take_profit_pct: Optional[Decimal] = Field(None, ge=0, description="Take profit percentage")

    @validator('symbols')
    def validate_symbols(cls, v):
        if not v:
            raise ValueError("At least one symbol must be specified")
        return [symbol.upper() for symbol in v]

    @validator('timeframes')
    def validate_timeframes(cls, v):
        valid_timeframes = ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1', 'W1', 'MN1']
        if not v:
            raise ValueError("At least one timeframe must be specified")
        for tf in v:
            if tf not in valid_timeframes:
                raise ValueError(f"Invalid timeframe: {tf}")
        return v


class StrategyCreate(StrategyBase):
    """Schema for creating a new strategy"""
    created_by: Optional[str] = Field(None, description="Creator username")


class StrategyUpdate(BaseModel):
    """Schema for updating an existing strategy"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    symbols: Optional[List[str]] = None
    timeframes: Optional[List[str]] = None
    status: Optional[StrategyStatusEnum] = None
    max_positions: Optional[int] = Field(None, ge=1, le=100)
    position_size_method: Optional[str] = None
    position_size_value: Optional[Decimal] = Field(None, ge=0, le=1)
    max_daily_loss: Optional[Decimal] = None
    max_drawdown: Optional[Decimal] = Field(None, ge=0, le=1)
    stop_loss_pct: Optional[Decimal] = Field(None, ge=0, le=1)
    take_profit_pct: Optional[Decimal] = Field(None, ge=0)

    @validator('symbols')
    def validate_symbols(cls, v):
        if v is not None:
            return [symbol.upper() for symbol in v]
        return v


class StrategyResponse(StrategyBase):
    """Schema for strategy responses"""
    id: UUID
    status: StrategyStatusEnum
    
    # Performance Tracking
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    total_pnl: Decimal = Decimal("0")
    max_consecutive_losses: int = 0
    current_consecutive_losses: int = 0
    
    # Metadata
    created_at: datetime
    updated_at: datetime
    created_by: Optional[str] = None
    last_signal_at: Optional[datetime] = None
    last_trade_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class StrategyListResponse(ListResponse[StrategyResponse]):
    """Paginated response for strategy lists"""
    pass


# Trading Signal Schemas
class TradingSignalBase(BaseModel):
    """Base trading signal schema"""
    symbol: str = Field(..., min_length=1, max_length=20, description="Trading symbol")
    signal_type: SignalTypeEnum = Field(..., description="Signal type")
    strength: SignalStrengthEnum = Field(default=SignalStrengthEnum.MODERATE, description="Signal strength")
    confidence: Decimal = Field(..., ge=0, le=1, description="Signal confidence (0-1)")
    
    # Price Information
    current_price: Decimal = Field(..., gt=0, description="Current market price")
    target_price: Optional[Decimal] = Field(None, gt=0, description="Target price")
    stop_loss_price: Optional[Decimal] = Field(None, gt=0, description="Stop loss price")
    take_profit_price: Optional[Decimal] = Field(None, gt=0, description="Take profit price")
    
    # Signal Context
    timeframe: str = Field(..., description="Signal timeframe")
    indicators: Dict[str, Any] = Field(default_factory=dict, description="Technical indicators")
    market_conditions: Dict[str, Any] = Field(default_factory=dict, description="Market conditions")
    
    # Metadata
    expires_at: Optional[datetime] = Field(None, description="Signal expiration time")
    notes: Optional[str] = Field(None, description="Additional notes")

    @validator('symbol')
    def validate_symbol(cls, v):
        return v.upper()


class TradingSignalCreate(TradingSignalBase):
    """Schema for creating a trading signal"""
    strategy_id: UUID = Field(..., description="Strategy ID")


class TradingSignalResponse(TradingSignalBase):
    """Schema for trading signal responses"""
    id: UUID
    strategy_id: UUID
    
    # Execution Tracking
    is_executed: bool = False
    executed_at: Optional[datetime] = None
    execution_price: Optional[Decimal] = None
    trade_id: Optional[UUID] = None
    
    # Performance
    pnl: Optional[Decimal] = None
    pnl_pct: Optional[Decimal] = None
    
    # Metadata
    created_at: datetime

    class Config:
        from_attributes = True


class TradingSignalListResponse(ListResponse[TradingSignalResponse]):
    """Paginated response for trading signal lists"""
    pass


# Backtest Schemas
class BacktestBase(BaseModel):
    """Base backtest schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Backtest name")
    description: Optional[str] = Field(None, description="Backtest description")
    start_date: datetime = Field(..., description="Backtest start date")
    end_date: datetime = Field(..., description="Backtest end date")
    initial_capital: Decimal = Field(..., gt=0, description="Initial capital")
    symbols: List[str] = Field(..., min_items=1, description="Symbols to backtest")
    timeframes: List[str] = Field(..., min_items=1, description="Timeframes to use")
    data_source: str = Field(default="historical", description="Data source")

    @validator('end_date')
    def validate_end_date(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError("End date must be after start date")
        return v

    @validator('symbols')
    def validate_symbols(cls, v):
        return [symbol.upper() for symbol in v]


class BacktestCreate(BacktestBase):
    """Schema for creating a backtest"""
    strategy_id: UUID = Field(..., description="Strategy ID")
    created_by: Optional[str] = Field(None, description="Creator username")


class BacktestResponse(BacktestBase):
    """Schema for backtest responses"""
    id: UUID
    strategy_id: UUID
    status: BacktestStatusEnum
    progress: Decimal = Decimal("0")
    
    # Results Summary
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: Decimal = Decimal("0")
    
    # Performance Metrics
    total_return: Decimal = Decimal("0")
    total_return_pct: Decimal = Decimal("0")
    max_drawdown: Decimal = Decimal("0")
    max_drawdown_duration: int = 0
    
    # Risk Metrics
    sharpe_ratio: Optional[Decimal] = None
    sortino_ratio: Optional[Decimal] = None
    calmar_ratio: Optional[Decimal] = None
    var_95: Optional[Decimal] = None
    
    # Trade Statistics
    avg_trade_return: Optional[Decimal] = None
    avg_winning_trade: Optional[Decimal] = None
    avg_losing_trade: Optional[Decimal] = None
    largest_winning_trade: Optional[Decimal] = None
    largest_losing_trade: Optional[Decimal] = None
    
    # Timing Statistics
    avg_trade_duration: Optional[Decimal] = None
    avg_time_in_market: Optional[Decimal] = None
    
    # Execution Details
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    detailed_results: Dict[str, Any] = Field(default_factory=dict)
    
    # Metadata
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


class BacktestListResponse(ListResponse[BacktestResponse]):
    """Paginated response for backtest lists"""
    pass


# Strategy Performance Schemas
class StrategyPerformanceBase(BaseModel):
    """Base strategy performance schema"""
    date: datetime = Field(..., description="Performance date")
    period_type: PeriodTypeEnum = Field(..., description="Period type")
    
    # Performance Metrics
    trades_count: int = Field(default=0, ge=0, description="Number of trades")
    winning_trades: int = Field(default=0, ge=0, description="Winning trades")
    losing_trades: int = Field(default=0, ge=0, description="Losing trades")
    win_rate: Decimal = Field(default=Decimal("0"), ge=0, le=1, description="Win rate")
    
    # Returns
    gross_pnl: Decimal = Field(default=Decimal("0"), description="Gross P&L")
    net_pnl: Decimal = Field(default=Decimal("0"), description="Net P&L")
    commissions: Decimal = Field(default=Decimal("0"), ge=0, description="Commissions")
    return_pct: Decimal = Field(default=Decimal("0"), description="Return percentage")
    
    # Risk Metrics
    volatility: Optional[Decimal] = Field(None, ge=0, description="Volatility")
    max_drawdown: Optional[Decimal] = Field(None, ge=0, le=1, description="Maximum drawdown")
    sharpe_ratio: Optional[Decimal] = Field(None, description="Sharpe ratio")
    sortino_ratio: Optional[Decimal] = Field(None, description="Sortino ratio")
    
    # Position Metrics
    avg_position_size: Optional[Decimal] = Field(None, ge=0, description="Average position size")
    max_position_size: Optional[Decimal] = Field(None, ge=0, description="Maximum position size")
    positions_held: int = Field(default=0, ge=0, description="Positions held")
    
    # Signal Metrics
    signals_generated: int = Field(default=0, ge=0, description="Signals generated")
    signals_executed: int = Field(default=0, ge=0, description="Signals executed")
    signal_execution_rate: Decimal = Field(default=Decimal("0"), ge=0, le=1, description="Signal execution rate")
    
    # Market Exposure
    time_in_market: Decimal = Field(default=Decimal("0"), ge=0, le=1, description="Time in market")
    long_exposure: Decimal = Field(default=Decimal("0"), ge=0, le=1, description="Long exposure")
    short_exposure: Decimal = Field(default=Decimal("0"), ge=0, le=1, description="Short exposure")


class StrategyPerformanceCreate(StrategyPerformanceBase):
    """Schema for creating strategy performance record"""
    strategy_id: UUID = Field(..., description="Strategy ID")


class StrategyPerformanceResponse(StrategyPerformanceBase):
    """Schema for strategy performance responses"""
    id: UUID
    strategy_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class StrategyPerformanceListResponse(ListResponse[StrategyPerformanceResponse]):
    """Paginated response for strategy performance lists"""
    pass


# Strategy Parameter Schemas
class StrategyParameterBase(BaseModel):
    """Base strategy parameter schema"""
    parameter_name: str = Field(..., min_length=1, max_length=100, description="Parameter name")
    parameter_type: str = Field(..., description="Parameter type (int, float, string, bool)")
    current_value: Any = Field(..., description="Current parameter value")
    default_value: Any = Field(..., description="Default parameter value")
    
    # Optimization Configuration
    min_value: Optional[Any] = Field(None, description="Minimum value for optimization")
    max_value: Optional[Any] = Field(None, description="Maximum value for optimization")
    step_size: Optional[Any] = Field(None, description="Step size for optimization")
    optimization_method: Optional[str] = Field(None, description="Optimization method")

    @validator('parameter_type')
    def validate_parameter_type(cls, v):
        valid_types = ['int', 'float', 'string', 'bool', 'list', 'dict']
        if v not in valid_types:
            raise ValueError(f"Invalid parameter type: {v}")
        return v


class StrategyParameterCreate(StrategyParameterBase):
    """Schema for creating strategy parameter"""
    strategy_id: UUID = Field(..., description="Strategy ID")


class StrategyParameterUpdate(BaseModel):
    """Schema for updating strategy parameter"""
    current_value: Optional[Any] = None
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None
    step_size: Optional[Any] = None
    optimization_method: Optional[str] = None


class StrategyParameterResponse(StrategyParameterBase):
    """Schema for strategy parameter responses"""
    id: UUID
    strategy_id: UUID
    
    # Optimization Results
    best_value: Optional[Any] = None
    best_performance: Optional[Decimal] = None
    optimization_runs: int = 0
    last_optimized_at: Optional[datetime] = None
    
    # Metadata
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class StrategyParameterListResponse(ListResponse[StrategyParameterResponse]):
    """Paginated response for strategy parameter lists"""
    pass


# Optimization Schemas
class OptimizationRequest(BaseModel):
    """Schema for parameter optimization requests"""
    strategy_id: UUID = Field(..., description="Strategy ID")
    parameters: List[str] = Field(..., min_items=1, description="Parameters to optimize")
    optimization_method: str = Field(default="grid_search", description="Optimization method")
    max_iterations: int = Field(default=100, ge=1, le=10000, description="Maximum iterations")
    target_metric: str = Field(default="total_return", description="Target optimization metric")
    
    # Backtest Configuration
    start_date: datetime = Field(..., description="Optimization start date")
    end_date: datetime = Field(..., description="Optimization end date")
    initial_capital: Decimal = Field(default=Decimal("100000"), gt=0, description="Initial capital")

    @validator('optimization_method')
    def validate_optimization_method(cls, v):
        valid_methods = ['grid_search', 'random_search', 'bayesian', 'genetic']
        if v not in valid_methods:
            raise ValueError(f"Invalid optimization method: {v}")
        return v

    @validator('target_metric')
    def validate_target_metric(cls, v):
        valid_metrics = [
            'total_return', 'sharpe_ratio', 'sortino_ratio', 'calmar_ratio',
            'max_drawdown', 'win_rate', 'profit_factor'
        ]
        if v not in valid_metrics:
            raise ValueError(f"Invalid target metric: {v}")
        return v


class OptimizationResult(BaseModel):
    """Schema for optimization results"""
    strategy_id: UUID
    optimization_id: UUID
    best_parameters: Dict[str, Any]
    best_performance: Decimal
    total_iterations: int
    completed_iterations: int
    optimization_time: float  # seconds
    
    # Performance Summary
    performance_metrics: Dict[str, Decimal]
    parameter_sensitivity: Dict[str, Decimal]
    
    # Metadata
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: str = "running"

    class Config:
        from_attributes = True


# Summary Schemas
class StrategyDashboard(BaseModel):
    """Schema for strategy dashboard summary"""
    total_strategies: int
    active_strategies: int
    total_signals_today: int
    total_trades_today: int
    total_pnl_today: Decimal
    
    # Top Performers
    top_strategies: List[StrategyResponse]
    recent_signals: List[TradingSignalResponse]
    active_backtests: List[BacktestResponse]
    
    # Performance Summary
    overall_win_rate: Decimal
    overall_sharpe_ratio: Optional[Decimal]
    total_portfolio_value: Decimal

    class Config:
        from_attributes = True
