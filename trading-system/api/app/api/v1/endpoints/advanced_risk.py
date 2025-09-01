"""
Advanced Risk Management API Endpoints

Provides REST API endpoints for institutional-grade risk analytics:
- Value at Risk (VaR) calculations with multiple methodologies
- Correlation analysis and matrix calculations
- Stress testing and scenario analysis
- Portfolio risk metrics and analytics
- Component VaR and risk attribution analysis
"""

import logging
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.advanced_risk import VaRMethod, RiskHorizon
from app.schemas.advanced_risk import (
    VaRCalculationCreate, VaRCalculationResponse, ComponentVaRResponse,
    CorrelationMatrixCreate, CorrelationMatrixResponse, CorrelationChangeResponse,
    StressTestCreate, StressTestResponse, RiskScenarioCreate, RiskScenarioResponse,
    PortfolioRiskMetricsResponse, RiskDashboard, BatchVaRRequest, BatchProcessingStatus,
    StressTestTypeEnum, RiskHorizonEnum
)
from app.services.advanced_risk_service import AdvancedRiskService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/var/calculate", response_model=VaRCalculationResponse)
async def calculate_var(
    account_id: UUID,
    method: VaRMethod,
    confidence_level: float = Query(0.95, ge=0.90, le=0.99, description="Confidence level (0.90-0.99)"),
    horizon_days: int = Query(1, ge=1, le=30, description="Risk horizon in days"),
    lookback_days: int = Query(252, ge=30, le=1000, description="Historical lookback period"),
    symbols: Optional[List[str]] = Query(None, description="Optional list of symbols to include"),
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate Value at Risk using specified methodology
    
    Supports multiple VaR calculation methods:
    - Historical VaR: Based on historical return distribution
    - Monte Carlo VaR: Simulation-based approach
    - Parametric VaR: Assumes normal distribution
    - Cornish-Fisher VaR: Adjusts for skewness and kurtosis
    """
    try:
        service = AdvancedRiskService(db)
        var_calculation = await service.calculate_var(
            account_id=account_id,
            method=method,
            confidence_level=confidence_level,
            horizon_days=horizon_days,
            lookback_days=lookback_days,
            symbols=symbols
        )
        
        return VaRCalculationResponse.model_validate(var_calculation)
        
    except ValueError as e:
        logger.error(f"VaR calculation validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"VaR calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="VaR calculation failed")


@router.post("/var/{var_calculation_id}/component", response_model=List[ComponentVaRResponse])
async def calculate_component_var(
    var_calculation_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate Component VaR for risk attribution analysis
    
    Decomposes portfolio VaR into individual position contributions,
    providing marginal VaR and risk contribution percentages.
    """
    try:
        service = AdvancedRiskService(db)
        component_vars = await service.calculate_component_var(var_calculation_id)
        
        return [ComponentVaRResponse.model_validate(cv) for cv in component_vars]
        
    except ValueError as e:
        logger.error(f"Component VaR validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Component VaR calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Component VaR calculation failed")


@router.get("/var/account/{account_id}", response_model=List[VaRCalculationResponse])
async def get_var_calculations(
    account_id: UUID,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results"),
    method: Optional[VaRMethod] = Query(None, description="Filter by VaR method"),
    db: AsyncSession = Depends(get_db)
):
    """Get historical VaR calculations for an account"""
    try:
        service = AdvancedRiskService(db)
        
        # Build query filters
        filters = {"account_id": account_id}
        if method:
            filters["method"] = method
            
        var_calculations = await service.get_multi(
            skip=0, 
            limit=limit,
            **filters
        )
        
        return [VaRCalculationResponse.model_validate(vc) for vc in var_calculations]
        
    except Exception as e:
        logger.error(f"Failed to retrieve VaR calculations: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve VaR calculations")


@router.post("/correlation/calculate", response_model=CorrelationMatrixResponse)
async def calculate_correlation_matrix(
    symbols: List[str],
    lookback_days: int = Query(252, ge=30, le=1000, description="Historical lookback period"),
    account_id: Optional[UUID] = Query(None, description="Optional account identifier"),
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate correlation matrix with principal component analysis
    
    Provides correlation matrix, eigenvalues, eigenvectors, and explained variance
    for portfolio risk analysis and dimensionality reduction.
    """
    try:
        if len(symbols) < 2:
            raise HTTPException(status_code=400, detail="At least 2 symbols required for correlation analysis")
        
        service = AdvancedRiskService(db)
        correlation_matrix = await service.calculate_correlation_matrix(
            symbols=symbols,
            lookback_days=lookback_days,
            account_id=account_id
        )
        
        return CorrelationMatrixResponse.model_validate(correlation_matrix)
        
    except ValueError as e:
        logger.error(f"Correlation matrix validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Correlation matrix calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Correlation matrix calculation failed")


@router.post("/correlation/changes", response_model=List[CorrelationChangeResponse])
async def detect_correlation_changes(
    symbols: List[str],
    lookback_days: int = Query(252, ge=30, le=1000, description="Historical lookback period"),
    threshold: float = Query(0.3, ge=0.1, le=1.0, description="Change detection threshold"),
    db: AsyncSession = Depends(get_db)
):
    """
    Detect significant changes in correlation structure
    
    Compares current correlation matrix with historical matrix to identify
    significant changes that may indicate regime shifts or market stress.
    """
    try:
        if len(symbols) < 2:
            raise HTTPException(status_code=400, detail="At least 2 symbols required for correlation analysis")
        
        service = AdvancedRiskService(db)
        correlation_changes = await service.detect_correlation_changes(
            symbols=symbols,
            lookback_days=lookback_days,
            threshold=threshold
        )
        
        return [CorrelationChangeResponse.model_validate(cc) for cc in correlation_changes]
        
    except Exception as e:
        logger.error(f"Correlation change detection failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Correlation change detection failed")


@router.post("/scenarios", response_model=RiskScenarioResponse)
async def create_risk_scenario(
    scenario: RiskScenarioCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new risk scenario for stress testing
    
    Defines asset-specific shocks that can be applied to portfolios
    for stress testing and scenario analysis.
    """
    try:
        service = AdvancedRiskService(db)
        risk_scenario = await service.create_risk_scenario(scenario)
        
        return RiskScenarioResponse.model_validate(risk_scenario)
        
    except ValueError as e:
        logger.error(f"Risk scenario validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Risk scenario creation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Risk scenario creation failed")


@router.get("/scenarios", response_model=List[RiskScenarioResponse])
async def get_risk_scenarios(
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results"),
    scenario_type: Optional[str] = Query(None, description="Filter by scenario type"),
    db: AsyncSession = Depends(get_db)
):
    """Get available risk scenarios for stress testing"""
    try:
        service = AdvancedRiskService(db)
        
        # Build query filters
        filters = {}
        if scenario_type:
            filters["scenario_type"] = scenario_type
            
        scenarios = await service.get_multi(
            skip=0,
            limit=limit,
            **filters
        )
        
        return [RiskScenarioResponse.model_validate(s) for s in scenarios]
        
    except Exception as e:
        logger.error(f"Failed to retrieve risk scenarios: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve risk scenarios")


@router.post("/stress-test", response_model=StressTestResponse)
async def run_stress_test(
    account_id: UUID,
    scenario_id: UUID,
    test_type: StressTestTypeEnum = StressTestTypeEnum.HYPOTHETICAL,
    db: AsyncSession = Depends(get_db)
):
    """
    Run stress test using predefined scenario
    
    Applies asset shocks from a risk scenario to a portfolio
    and calculates the resulting P&L impact and portfolio value changes.
    """
    try:
        service = AdvancedRiskService(db)
        stress_test = await service.run_stress_test(
            account_id=account_id,
            scenario_id=scenario_id,
            test_type=test_type
        )
        
        return StressTestResponse.model_validate(stress_test)
        
    except ValueError as e:
        logger.error(f"Stress test validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Stress test failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Stress test failed")


@router.get("/stress-test/account/{account_id}", response_model=List[StressTestResponse])
async def get_stress_tests(
    account_id: UUID,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results"),
    test_type: Optional[StressTestTypeEnum] = Query(None, description="Filter by test type"),
    db: AsyncSession = Depends(get_db)
):
    """Get historical stress test results for an account"""
    try:
        service = AdvancedRiskService(db)
        
        # Build query filters
        filters = {"account_id": account_id}
        if test_type:
            filters["test_type"] = test_type
            
        stress_tests = await service.get_multi(
            skip=0,
            limit=limit,
            **filters
        )
        
        return [StressTestResponse.model_validate(st) for st in stress_tests]
        
    except Exception as e:
        logger.error(f"Failed to retrieve stress tests: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve stress tests")


@router.post("/portfolio-metrics", response_model=PortfolioRiskMetricsResponse)
async def calculate_portfolio_risk_metrics(
    account_id: UUID,
    horizon: RiskHorizonEnum = RiskHorizonEnum.ONE_DAY,
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate comprehensive portfolio risk metrics
    
    Provides concentration metrics, diversification ratios, volatility,
    VaR estimates, expected shortfall, drawdown analysis, and higher moments.
    """
    try:
        service = AdvancedRiskService(db)
        risk_metrics = await service.calculate_portfolio_risk_metrics(
            account_id=account_id,
            horizon=horizon
        )
        
        return PortfolioRiskMetricsResponse.model_validate(risk_metrics)
        
    except ValueError as e:
        logger.error(f"Portfolio metrics validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Portfolio metrics calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Portfolio metrics calculation failed")


@router.get("/portfolio-metrics/account/{account_id}", response_model=List[PortfolioRiskMetricsResponse])
async def get_portfolio_risk_metrics(
    account_id: UUID,
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results"),
    horizon: Optional[RiskHorizonEnum] = Query(None, description="Filter by risk horizon"),
    db: AsyncSession = Depends(get_db)
):
    """Get historical portfolio risk metrics for an account"""
    try:
        service = AdvancedRiskService(db)
        
        # Build query filters
        filters = {"account_id": account_id}
        if horizon:
            filters["horizon"] = horizon
            
        metrics = await service.get_multi(
            skip=0,
            limit=limit,
            **filters
        )
        
        return [PortfolioRiskMetricsResponse.model_validate(m) for m in metrics]
        
    except Exception as e:
        logger.error(f"Failed to retrieve portfolio metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve portfolio metrics")


@router.get("/dashboard/{account_id}", response_model=RiskDashboard)
async def get_risk_dashboard(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get comprehensive risk dashboard data
    
    Provides a consolidated view of all risk metrics including VaR calculations,
    portfolio metrics, stress test results, and correlation matrices.
    """
    try:
        service = AdvancedRiskService(db)
        dashboard = await service.get_risk_dashboard(account_id)
        
        return dashboard
        
    except Exception as e:
        logger.error(f"Risk dashboard generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Risk dashboard generation failed")


@router.post("/var/batch", response_model=BatchProcessingStatus)
async def batch_calculate_var(
    request: BatchVaRRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Process batch VaR calculations for multiple accounts/methods
    
    Efficiently calculates VaR for multiple accounts and methods in parallel,
    providing batch processing status and results.
    """
    try:
        service = AdvancedRiskService(db)
        
        # For large batches, process in background
        if len(request.account_ids) * len(request.methods) > 10:
            # Add background task for large batches
            background_tasks.add_task(
                service.batch_calculate_var,
                request
            )
            
            return BatchProcessingStatus(
                batch_id=None,
                total_items=len(request.account_ids) * len(request.methods),
                completed_items=0,
                failed_items=0,
                success_rate=0.0,
                results=[],
                processing_time_seconds=0.0,
                status="processing"
            )
        else:
            # Process small batches synchronously
            result = await service.batch_calculate_var(request)
            return result
        
    except ValueError as e:
        logger.error(f"Batch VaR validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Batch VaR processing failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Batch VaR processing failed")


@router.get("/health")
async def health_check():
    """Health check endpoint for advanced risk management service"""
    return {
        "status": "healthy",
        "service": "advanced_risk_management",
        "timestamp": datetime.utcnow(),
        "features": [
            "var_calculation",
            "component_var",
            "correlation_analysis",
            "stress_testing",
            "portfolio_metrics",
            "risk_dashboard",
            "batch_processing"
        ]
    }


@router.get("/methods")
async def get_available_methods():
    """Get available VaR calculation methods and risk analysis options"""
    return {
        "var_methods": [method.value for method in VaRMethod],
        "stress_test_types": [test_type.value for test_type in StressTestTypeEnum],
        "risk_horizons": [horizon.value for horizon in RiskHorizonEnum],
        "confidence_levels": [0.90, 0.95, 0.99],
        "default_lookback_days": 252,
        "max_lookback_days": 1000,
        "supported_features": {
            "monte_carlo_simulations": True,
            "cornish_fisher_adjustment": True,
            "principal_component_analysis": True,
            "correlation_change_detection": True,
            "component_var_attribution": True,
            "batch_processing": True
        }
    }
