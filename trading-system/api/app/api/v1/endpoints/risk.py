"""
Risk Management API Endpoints
FastAPI routes for risk management, position sizing, and risk validation
"""
import time
from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.risk_service import RiskManagementService
from app.schemas.risk import (
    RiskLimitsCreate, RiskLimitsUpdate, RiskLimitsResponse, RiskLimitsListResponse,
    PositionSizeRequest, PositionSizeResponse, PositionSizeCalculationResponse,
    TradeRiskValidationRequest, RiskValidationResult, TradeRiskValidationResponse,
    AccountMetricsResponse, AccountMetricsListResponse,
    RiskEventResponse, RiskEventListResponse,
    EmergencyStopRequest, EmergencyStopResponse,
    RiskDashboardResponse, RiskDashboardDataResponse,
    DailyRiskSummaryResponse, PositionRiskResponse
)
from app.schemas.common import BaseResponse
from app.core.exceptions import ValidationException, TradingSystemException
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


def get_risk_service(db: Session = Depends(get_db)) -> RiskManagementService:
    """Dependency to get risk management service"""
    return RiskManagementService(db)


# Risk Limits Endpoints
@router.post("/limits", response_model=BaseResponse, status_code=status.HTTP_201_CREATED)
async def create_risk_limits(
    risk_limits: RiskLimitsCreate,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Create new risk limits for an account"""
    try:
        logger.info(f"Creating risk limits for account {risk_limits.account_id}")
        
        result = await risk_service.create_risk_limits(risk_limits)
        
        return BaseResponse(
            success=True,
            data=result,
            message="Risk limits created successfully",
            timestamp=time.time()
        )
    
    except ValidationException as e:
        logger.error(f"Validation error creating risk limits: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error creating risk limits: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.get("/limits/{account_id}", response_model=RiskLimitsListResponse)
async def get_risk_limits(
    account_id: str,
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get risk limits for an account"""
    try:
        logger.info(f"Getting risk limits for account {account_id}")
        
        limits = await risk_service.get_risk_limits(account_id, symbol)
        
        return BaseResponse(
            success=True,
            data=[RiskLimitsResponse.from_orm(limit) for limit in limits],
            message=f"Retrieved {len(limits)} risk limits"
        )
    
    except Exception as e:
        logger.error(f"Error getting risk limits: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.put("/limits/{limits_id}", response_model=BaseResponse)
async def update_risk_limits(
    limits_id: int,
    update_data: RiskLimitsUpdate,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Update existing risk limits"""
    try:
        logger.info(f"Updating risk limits {limits_id}")
        
        result = await risk_service.update_risk_limits(limits_id, update_data)
        
        return BaseResponse(
            success=True,
            data=result,
            message="Risk limits updated successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error updating risk limits: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error updating risk limits: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Position Sizing Endpoints
@router.post("/position-size", response_model=PositionSizeCalculationResponse)
async def calculate_position_size(
    request: PositionSizeRequest,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Calculate optimal position size based on risk parameters"""
    try:
        logger.info(f"Calculating position size for {request.symbol} on account {request.account_id}")
        
        result = await risk_service.calculate_position_size(request)
        
        return BaseResponse(
            success=True,
            data=result,
            message="Position size calculated successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error calculating position size: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error calculating position size: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Risk Validation Endpoints
@router.post("/validate-trade", response_model=TradeRiskValidationResponse)
async def validate_trade_risk(
    request: TradeRiskValidationRequest,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Validate trade against all risk limits"""
    try:
        logger.info(f"Validating trade risk for {request.symbol} on account {request.account_id}")
        
        result = await risk_service.validate_trade_risk(request)
        
        return BaseResponse(
            success=True,
            data=result,
            message="Trade risk validation completed"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error in trade risk validation: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error validating trade risk: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Account Metrics Endpoints
@router.get("/metrics/{account_id}", response_model=BaseResponse)
async def get_account_metrics(
    account_id: str,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get latest account risk metrics"""
    try:
        logger.info(f"Getting account metrics for {account_id}")
        
        metrics = await risk_service.get_account_metrics(account_id)
        if not metrics:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account metrics not found")
        
        return BaseResponse(
            success=True,
            data=metrics,
            message="Account metrics retrieved successfully"
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error getting account metrics: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.post("/metrics/{account_id}/update", response_model=BaseResponse)
async def update_account_metrics(
    account_id: str,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Update real-time account metrics"""
    try:
        logger.info(f"Updating account metrics for {account_id}")
        
        metrics = await risk_service.update_account_metrics(account_id)
        
        return BaseResponse(
            success=True,
            data=metrics,
            message="Account metrics updated successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error updating account metrics: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error updating account metrics: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Risk Events Endpoints
@router.get("/events/{account_id}", response_model=RiskEventListResponse)
async def get_risk_events(
    account_id: str,
    limit: int = Query(50, ge=1, le=200, description="Maximum number of events to return"),
    resolved: Optional[bool] = Query(None, description="Filter by resolution status"),
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get risk events for an account"""
    try:
        logger.info(f"Getting risk events for account {account_id}")
        
        events = await risk_service.get_risk_events(account_id, limit, resolved)
        
        return BaseResponse(
            success=True,
            data=[RiskEventResponse.from_orm(event) for event in events],
            message=f"Retrieved {len(events)} risk events"
        )
    
    except Exception as e:
        logger.error(f"Error getting risk events: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.post("/events/{event_id}/resolve", response_model=BaseResponse)
async def resolve_risk_event(
    event_id: int,
    resolution_note: Optional[str] = None,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Mark risk event as resolved"""
    try:
        logger.info(f"Resolving risk event {event_id}")
        
        event = await risk_service.resolve_risk_event(event_id, resolution_note)
        
        return BaseResponse(
            success=True,
            data=event,
            message="Risk event resolved successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error resolving risk event: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error resolving risk event: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Emergency Actions Endpoints
@router.post("/emergency-stop", response_model=BaseResponse)
async def emergency_stop(
    request: EmergencyStopRequest,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Execute emergency stop procedures"""
    try:
        logger.warning(f"Emergency stop requested for account {request.account_id}: {request.reason}")
        
        result = await risk_service.emergency_stop(request)
        
        return BaseResponse(
            success=True,
            data=result,
            message="Emergency stop executed successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error in emergency stop: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error executing emergency stop: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Daily Risk Summary Endpoints
@router.get("/summary/{account_id}/{summary_date}", response_model=BaseResponse)
async def get_daily_risk_summary(
    account_id: str,
    summary_date: date,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get daily risk summary for specific date"""
    try:
        logger.info(f"Getting daily risk summary for account {account_id} on {summary_date}")
        
        summary = await risk_service.get_daily_risk_summary(account_id, summary_date)
        if not summary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Daily risk summary not found")
        
        return BaseResponse(
            success=True,
            data=summary,
            message="Daily risk summary retrieved successfully"
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error getting daily risk summary: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


@router.post("/summary/{account_id}/{summary_date}", response_model=BaseResponse)
async def create_daily_risk_summary(
    account_id: str,
    summary_date: date,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Create daily risk summary"""
    try:
        logger.info(f"Creating daily risk summary for account {account_id} on {summary_date}")
        
        summary = await risk_service.create_daily_risk_summary(account_id, summary_date)
        
        return BaseResponse(
            success=True,
            data=summary,
            message="Daily risk summary created successfully"
        )
    
    except ValidationException as e:
        logger.error(f"Validation error creating daily risk summary: {str(e)}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error creating daily risk summary: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Position Risk Endpoints
@router.get("/positions/{account_id}", response_model=BaseResponse)
async def get_position_risks(
    account_id: str,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get position-level risk metrics"""
    try:
        logger.info(f"Getting position risks for account {account_id}")
        
        position_risks = await risk_service.get_position_risks(account_id)
        
        return BaseResponse(
            success=True,
            data=position_risks,
            message=f"Retrieved {len(position_risks)} position risk metrics"
        )
    
    except Exception as e:
        logger.error(f"Error getting position risks: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# VaR Calculation Endpoints
@router.get("/var/{account_id}", response_model=BaseResponse)
async def calculate_portfolio_var(
    account_id: str,
    confidence_level: float = Query(0.95, ge=0.5, le=0.999, description="VaR confidence level"),
    time_horizon: int = Query(1, ge=1, le=30, description="Time horizon in days"),
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Calculate Value at Risk for portfolio"""
    try:
        logger.info(f"Calculating VaR for account {account_id}")
        
        from decimal import Decimal
        var_amount = await risk_service.calculate_portfolio_var(
            account_id, 
            Decimal(str(confidence_level)), 
            time_horizon
        )
        
        return BaseResponse(
            success=True,
            data={
                "account_id": account_id,
                "var_amount": float(var_amount),
                "confidence_level": confidence_level,
                "time_horizon": time_horizon,
                "currency": "USD"  # Would be dynamic based on account
            },
            message="VaR calculated successfully"
        )
    
    except Exception as e:
        logger.error(f"Error calculating VaR: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Risk Dashboard Endpoint
@router.get("/dashboard/{account_id}", response_model=RiskDashboardDataResponse)
async def get_risk_dashboard(
    account_id: str,
    risk_service: RiskManagementService = Depends(get_risk_service)
):
    """Get comprehensive risk dashboard data"""
    try:
        logger.info(f"Getting risk dashboard for account {account_id}")
        
        # Get all dashboard components
        account_metrics = await risk_service.get_account_metrics(account_id)
        if not account_metrics:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account metrics not found")
        
        risk_limits = await risk_service.get_risk_limits(account_id)
        recent_events = await risk_service.get_risk_events(account_id, limit=10, resolved=False)
        position_risks = await risk_service.get_position_risks(account_id)
        
        # Get today's summary if available
        from datetime import date
        today = date.today()
        daily_summary = await risk_service.get_daily_risk_summary(account_id, today)
        
        # Calculate overall risk score (simplified)
        overall_risk_score = account_metrics.risk_score
        
        # Generate recommendations based on current state
        recommendations = []
        if account_metrics.risk_status.value in ['warning', 'critical', 'breach']:
            recommendations.append("Review current positions and consider reducing exposure")
        if len([e for e in recent_events if not e.is_resolved]) > 0:
            recommendations.append("Address unresolved risk events")
        if account_metrics.current_drawdown > 5:  # 5% drawdown threshold
            recommendations.append("Current drawdown exceeds 5% - monitor closely")
        
        dashboard_data = RiskDashboardResponse(
            account_metrics=AccountMetricsResponse.from_orm(account_metrics),
            risk_limits=[RiskLimitsResponse.from_orm(limit) for limit in risk_limits],
            recent_events=[RiskEventResponse.from_orm(event) for event in recent_events],
            position_risks=[PositionRiskResponse.from_orm(risk) for risk in position_risks],
            daily_summary=DailyRiskSummaryResponse.from_orm(daily_summary) if daily_summary else None,
            drawdown_history=[],  # Would populate with actual drawdown history
            overall_risk_score=overall_risk_score,
            risk_recommendations=recommendations
        )
        
        return BaseResponse(
            success=True,
            data=dashboard_data,
            message="Risk dashboard data retrieved successfully"
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error getting risk dashboard: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


# Health Check Endpoint
@router.get("/health", response_model=BaseResponse)
async def risk_health_check():
    """Risk management service health check"""
    import time
    return BaseResponse(
        success=True,
        data={
            "service": "risk_management",
            "status": "healthy",
            "version": "1.0.0"
        },
        message="Risk management service is healthy",
        timestamp=time.time()
    )
