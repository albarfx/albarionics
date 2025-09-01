"""
Risk Management Schemas
Pydantic models for risk management API requests and responses
"""
from decimal import Decimal
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from enum import Enum

from app.schemas.common import BaseResponse, ListResponse


class RiskLimitType(str, Enum):
    """Risk limit types"""
    POSITION_SIZE = "position_size"
    DAILY_LOSS = "daily_loss"
    DRAWDOWN = "drawdown"
    EXPOSURE = "exposure"
    LEVERAGE = "leverage"
    VAR = "var"


class RiskStatus(str, Enum):
    """Risk status levels"""
    SAFE = "safe"
    WARNING = "warning"
    CRITICAL = "critical"
    BREACH = "breach"


class PositionSizingMethod(str, Enum):
    """Position sizing algorithms"""
    FIXED_PERCENT = "fixed_percent"
    VOLATILITY_BASED = "volatility_based"
    KELLY_CRITERION = "kelly_criterion"
    FIXED_FRACTIONAL = "fixed_fractional"
    ATR_BASED = "atr_based"


# Risk Limits Schemas
class RiskLimitsBase(BaseModel):
    """Base risk limits schema"""
    limit_type: RiskLimitType
    max_position_size: Optional[Decimal] = Field(None, ge=0, description="Maximum position size per trade")
    max_daily_loss: Optional[Decimal] = Field(None, ge=0, description="Maximum daily loss amount")
    max_drawdown_percent: Optional[Decimal] = Field(None, ge=0, le=100, description="Maximum drawdown percentage")
    max_exposure_percent: Optional[Decimal] = Field(None, ge=0, le=100, description="Maximum exposure per symbol/currency")
    max_leverage: Optional[Decimal] = Field(None, ge=1, description="Maximum leverage ratio")
    var_confidence: Optional[Decimal] = Field(None, ge=0.5, le=0.999, description="VaR confidence level")
    var_limit: Optional[Decimal] = Field(None, ge=0, description="VaR limit amount")
    risk_percent_per_trade: Decimal = Field(Decimal('2.0'), ge=0.1, le=10, description="Risk per trade (%)")
    position_sizing_method: PositionSizingMethod = PositionSizingMethod.FIXED_PERCENT
    symbol: Optional[str] = Field(None, max_length=20, description="Symbol-specific limits")
    currency: Optional[str] = Field(None, max_length=10, description="Currency-specific limits")
    is_active: bool = True

    @validator('max_drawdown_percent')
    def validate_drawdown_percent(cls, v):
        if v is not None and v > 50:
            raise ValueError('Maximum drawdown cannot exceed 50%')
        return v

    @validator('risk_percent_per_trade')
    def validate_risk_percent(cls, v):
        if v > 5:
            raise ValueError('Risk per trade should not exceed 5% for safety')
        return v


class RiskLimitsCreate(RiskLimitsBase):
    """Create risk limits schema"""
    account_id: str = Field(..., max_length=50, description="Account ID")


class RiskLimitsUpdate(BaseModel):
    """Update risk limits schema"""
    max_position_size: Optional[Decimal] = Field(None, ge=0)
    max_daily_loss: Optional[Decimal] = Field(None, ge=0)
    max_drawdown_percent: Optional[Decimal] = Field(None, ge=0, le=100)
    max_exposure_percent: Optional[Decimal] = Field(None, ge=0, le=100)
    max_leverage: Optional[Decimal] = Field(None, ge=1)
    var_confidence: Optional[Decimal] = Field(None, ge=0.5, le=0.999)
    var_limit: Optional[Decimal] = Field(None, ge=0)
    risk_percent_per_trade: Optional[Decimal] = Field(None, ge=0.1, le=10)
    position_sizing_method: Optional[PositionSizingMethod] = None
    is_active: Optional[bool] = None


class RiskLimitsResponse(RiskLimitsBase):
    """Risk limits response schema"""
    id: int
    account_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Position Sizing Schemas
class PositionSizeRequest(BaseModel):
    """Position size calculation request"""
    account_id: str = Field(..., max_length=50)
    symbol: str = Field(..., max_length=20)
    risk_percent: Optional[Decimal] = Field(None, ge=0.1, le=10, description="Risk percentage override")
    stop_loss_pips: Optional[int] = Field(None, ge=1, le=10000, description="Stop loss in pips")
    stop_loss_price: Optional[Decimal] = Field(None, gt=0, description="Stop loss price")
    entry_price: Optional[Decimal] = Field(None, gt=0, description="Entry price")
    sizing_method: Optional[PositionSizingMethod] = None
    account_equity: Optional[Decimal] = Field(None, gt=0, description="Account equity override")

    @validator('stop_loss_pips', 'stop_loss_price')
    def validate_stop_loss(cls, v, values):
        # At least one stop loss method must be provided
        if 'stop_loss_pips' in values and 'stop_loss_price' in values:
            if values.get('stop_loss_pips') is None and values.get('stop_loss_price') is None and v is None:
                raise ValueError('Either stop_loss_pips or stop_loss_price must be provided')
        return v


class PositionSizeResponse(BaseModel):
    """Position size calculation response"""
    recommended_size: Decimal = Field(..., description="Recommended position size")
    max_size: Decimal = Field(..., description="Maximum allowed position size")
    risk_amount: Decimal = Field(..., description="Amount at risk")
    risk_percent: Decimal = Field(..., description="Risk as percentage of account")
    sizing_method: PositionSizingMethod = Field(..., description="Sizing method used")
    account_equity: Decimal = Field(..., description="Account equity used in calculation")
    stop_loss_distance: Optional[Decimal] = Field(None, description="Stop loss distance in price")
    stop_loss_pips: Optional[int] = Field(None, description="Stop loss distance in pips")
    warnings: List[str] = Field(default_factory=list, description="Risk warnings")
    calculation_time: datetime = Field(default_factory=datetime.utcnow)


# Risk Validation Schemas
class TradeRiskValidationRequest(BaseModel):
    """Trade risk validation request"""
    account_id: str = Field(..., max_length=50)
    symbol: str = Field(..., max_length=20)
    volume: Decimal = Field(..., gt=0, description="Trade volume")
    order_type: str = Field(..., description="Order type")
    entry_price: Optional[Decimal] = Field(None, gt=0, description="Entry price")
    stop_loss: Optional[Decimal] = Field(None, gt=0, description="Stop loss price")
    take_profit: Optional[Decimal] = Field(None, gt=0, description="Take profit price")


class RiskValidationResult(BaseModel):
    """Risk validation result"""
    is_valid: bool = Field(..., description="Whether trade passes risk validation")
    risk_score: Decimal = Field(..., ge=0, le=100, description="Risk score (0-100)")
    risk_status: RiskStatus = Field(..., description="Overall risk status")
    position_size_valid: bool = Field(..., description="Position size within limits")
    daily_loss_valid: bool = Field(..., description="Daily loss within limits")
    drawdown_valid: bool = Field(..., description="Drawdown within limits")
    exposure_valid: bool = Field(..., description="Exposure within limits")
    leverage_valid: bool = Field(..., description="Leverage within limits")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Risk warnings")
    recommendations: List[str] = Field(default_factory=list, description="Risk recommendations")
    validation_time: datetime = Field(default_factory=datetime.utcnow)


# Account Metrics Schemas
class AccountMetricsResponse(BaseModel):
    """Account metrics response"""
    account_id: str
    equity: Decimal
    balance: Decimal
    margin_used: Decimal
    margin_free: Decimal
    margin_level: Decimal
    current_drawdown: Decimal
    max_drawdown: Decimal
    daily_pnl: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    total_positions: int
    long_positions: int
    short_positions: int
    total_exposure: Decimal
    var_1day: Optional[Decimal] = None
    var_5day: Optional[Decimal] = None
    risk_score: Decimal
    risk_status: RiskStatus
    calculation_time: datetime

    class Config:
        from_attributes = True


# Risk Event Schemas
class RiskEventResponse(BaseModel):
    """Risk event response"""
    id: int
    account_id: str
    event_type: RiskLimitType
    risk_status: RiskStatus
    current_value: Decimal
    limit_value: Decimal
    breach_amount: Optional[Decimal] = None
    symbol: Optional[str] = None
    trade_id: Optional[int] = None
    position_ticket: Optional[str] = None
    action_taken: Optional[str] = None
    is_resolved: bool
    resolution_time: Optional[datetime] = None
    message: Optional[str] = None
    severity: int
    created_at: datetime

    class Config:
        from_attributes = True


# Drawdown Schemas
class DrawdownHistoryResponse(BaseModel):
    """Drawdown history response"""
    id: int
    account_id: str
    peak_equity: Decimal
    trough_equity: Decimal
    drawdown_amount: Decimal
    drawdown_percent: Decimal
    peak_date: datetime
    trough_date: datetime
    recovery_date: Optional[datetime] = None
    duration_days: Optional[int] = None
    is_recovered: bool
    is_max_drawdown: bool
    created_at: datetime

    class Config:
        from_attributes = True


# Daily Risk Summary Schemas
class DailyRiskSummaryResponse(BaseModel):
    """Daily risk summary response"""
    account_id: str
    summary_date: date
    starting_equity: Decimal
    ending_equity: Decimal
    daily_pnl: Decimal
    daily_return_percent: Decimal
    max_drawdown: Decimal
    max_exposure: Decimal
    avg_position_size: Decimal
    max_position_size: Decimal
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: Decimal
    risk_events_count: int
    limit_breaches: int
    emergency_stops: int
    daily_volatility: Optional[Decimal] = None
    var_1day: Optional[Decimal] = None

    class Config:
        from_attributes = True


# Position Risk Schemas
class PositionRiskResponse(BaseModel):
    """Position risk response"""
    position_ticket: str
    symbol: str
    volume: Decimal
    open_price: Decimal
    current_price: Decimal
    unrealized_pnl: Decimal
    position_value: Decimal
    risk_amount: Decimal
    risk_percent: Decimal
    stop_loss: Optional[Decimal] = None
    take_profit: Optional[Decimal] = None
    stop_loss_distance: Optional[Decimal] = None
    stop_loss_pips: Optional[int] = None
    daily_volatility: Optional[Decimal] = None
    beta: Optional[Decimal] = None
    correlation_score: Optional[Decimal] = None
    position_age_hours: int
    last_updated: datetime

    class Config:
        from_attributes = True


# Risk Dashboard Schemas
class RiskDashboardResponse(BaseModel):
    """Comprehensive risk dashboard response"""
    account_metrics: AccountMetricsResponse
    risk_limits: List[RiskLimitsResponse]
    recent_events: List[RiskEventResponse]
    position_risks: List[PositionRiskResponse]
    daily_summary: Optional[DailyRiskSummaryResponse] = None
    drawdown_history: List[DrawdownHistoryResponse]
    overall_risk_score: Decimal = Field(..., ge=0, le=100)
    risk_recommendations: List[str] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.utcnow)


# Emergency Actions Schemas
class EmergencyStopRequest(BaseModel):
    """Emergency stop request"""
    account_id: str = Field(..., max_length=50)
    reason: str = Field(..., max_length=500, description="Reason for emergency stop")
    close_positions: bool = Field(True, description="Close all positions")
    cancel_orders: bool = Field(True, description="Cancel all pending orders")
    disable_trading: bool = Field(True, description="Disable further trading")


class EmergencyStopResponse(BaseModel):
    """Emergency stop response"""
    success: bool
    positions_closed: int
    orders_cancelled: int
    trading_disabled: bool
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Risk Configuration Schemas
class RiskConfigurationRequest(BaseModel):
    """Risk configuration request"""
    account_id: str = Field(..., max_length=50)
    global_risk_limits: RiskLimitsCreate
    symbol_specific_limits: Optional[List[RiskLimitsCreate]] = None
    position_sizing_config: Optional[dict] = None
    alert_settings: Optional[dict] = None


class RiskConfigurationResponse(BaseModel):
    """Risk configuration response"""
    account_id: str
    global_limits: RiskLimitsResponse
    symbol_limits: List[RiskLimitsResponse]
    configuration_status: str
    last_updated: datetime
    warnings: List[str] = Field(default_factory=list)


# API Response Wrappers
class RiskLimitsListResponse(ListResponse[RiskLimitsResponse]):
    """Risk limits list response"""
    pass


class AccountMetricsListResponse(ListResponse[AccountMetricsResponse]):
    """Account metrics list response"""
    pass


class RiskEventListResponse(ListResponse[RiskEventResponse]):
    """Risk events list response"""
    pass


class PositionSizeCalculationResponse(BaseResponse):
    """Position size calculation response"""
    data: PositionSizeResponse


class TradeRiskValidationResponse(BaseResponse):
    """Trade risk validation response"""
    data: RiskValidationResult


class RiskDashboardDataResponse(BaseResponse):
    """Risk dashboard data response"""
    data: RiskDashboardResponse
