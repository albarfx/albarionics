"""
Strategy API Endpoints

This module provides FastAPI endpoints for the trading strategy framework,
including strategy management, signal generation, backtesting, and performance analytics.
"""

import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import (
    ValidationException, TradingSystemException, ExecutionException
)
from app.schemas.strategy import (
    StrategyCreate, StrategyUpdate, StrategyResponse, StrategyListResponse,
    TradingSignalCreate, TradingSignalResponse, TradingSignalListResponse,
    BacktestCreate, BacktestResponse, BacktestListResponse,
    StrategyPerformanceResponse, StrategyPerformanceListResponse,
    OptimizationRequest, OptimizationResult,
    StrategyDashboard,
    StrategyStatusEnum, SignalTypeEnum, BacktestStatusEnum
)
from app.schemas.common import BaseResponse
from app.services.strategy_service import StrategyService

logger = logging.getLogger(__name__)
router = APIRouter()


# Strategy Management Endpoints
@router.post("/strategies", response_model=BaseResponse)
async def create_strategy(
    strategy_data: StrategyCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new trading strategy
    
    - **name**: Unique strategy name
    - **strategy_type**: Type of strategy (e.g., mean_reversion, momentum)
    - **parameters**: Strategy-specific parameters
    - **symbols**: List of trading symbols
    - **timeframes**: List of timeframes to use
    """
    try:
        service = StrategyService(db)
        strategy = await service.create_strategy(strategy_data)
        
        return BaseResponse(
            success=True,
            message="Strategy created successfully",
            data=strategy
        )
    
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except TradingSystemException as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating strategy: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/strategies", response_model=BaseResponse)
async def get_strategies(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    status: Optional[StrategyStatusEnum] = Query(None, description="Filter by strategy status"),
    strategy_type: Optional[str] = Query(None, description="Filter by strategy type"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of trading strategies with optional filtering
    
    - **skip**: Number of records to skip for pagination
    - **limit**: Maximum number of records to return
    - **status**: Filter by strategy status
    - **strategy_type**: Filter by strategy type
    """
    try:
        service = StrategyService(db)
        
        # Build filters
        filters = {}
        if status:
            filters['status'] = status
        if strategy_type:
            filters['strategy_type'] = strategy_type
        
        strategies = await service.get_multi(skip=skip, limit=limit, **filters)
        total = await service.count(**filters)
        
        response_data = StrategyListResponse(
            items=strategies,
            total=total,
            page=skip // limit + 1,
            size=limit,
            pages=(total + limit - 1) // limit
        )
        
        return BaseResponse(
            success=True,
            message="Strategies retrieved successfully",
            data=response_data
        )
    
    except Exception as e:
        logger.error(f"Error getting strategies: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/strategies/{strategy_id}", response_model=BaseResponse)
async def get_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific strategy by ID
    
    - **strategy_id**: UUID of the strategy
    """
    try:
        service = StrategyService(db)
        strategy = await service.get_by_id(strategy_id)
        
        if not strategy:
            raise HTTPException(status_code=404, detail="Strategy not found")
        
        return BaseResponse(
            success=True,
            message="Strategy retrieved successfully",
            data=StrategyResponse.from_orm(strategy)
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting strategy {strategy_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/strategies/{strategy_id}", response_model=BaseResponse)
async def update_strategy(
    strategy_id: UUID,
    strategy_data: StrategyUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Update an existing strategy
    
    - **strategy_id**: UUID of the strategy to update
    - **strategy_data**: Updated strategy data
    """
    try:
        service = StrategyService(db)
        strategy = await service.update_strategy(strategy_id, strategy_data)
        
        return BaseResponse(
            success=True,
            message="Strategy updated successfully",
            data=strategy
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating strategy {strategy_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/strategies/{strategy_id}", response_model=BaseResponse)
async def delete_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a strategy
    
    - **strategy_id**: UUID of the strategy to delete
    """
    try:
        service = StrategyService(db)
        await service.remove(strategy_id)
        
        return BaseResponse(
            success=True,
            message="Strategy deleted successfully",
            data=None
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error deleting strategy {strategy_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Strategy Control Endpoints
@router.post("/strategies/{strategy_id}/activate", response_model=BaseResponse)
async def activate_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Activate a strategy for live trading
    
    - **strategy_id**: UUID of the strategy to activate
    """
    try:
        service = StrategyService(db)
        strategy = await service.activate_strategy(strategy_id)
        
        return BaseResponse(
            success=True,
            message="Strategy activated successfully",
            data=strategy
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error activating strategy {strategy_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/strategies/{strategy_id}/deactivate", response_model=BaseResponse)
async def deactivate_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Deactivate a strategy
    
    - **strategy_id**: UUID of the strategy to deactivate
    """
    try:
        service = StrategyService(db)
        strategy = await service.deactivate_strategy(strategy_id)
        
        return BaseResponse(
            success=True,
            message="Strategy deactivated successfully",
            data=strategy
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error deactivating strategy {strategy_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/strategies/active", response_model=BaseResponse)
async def get_active_strategies(
    db: AsyncSession = Depends(get_db)
):
    """
    Get all active strategies
    """
    try:
        service = StrategyService(db)
        strategies = await service.get_active_strategies()
        
        return BaseResponse(
            success=True,
            message="Active strategies retrieved successfully",
            data=strategies
        )
    
    except Exception as e:
        logger.error(f"Error getting active strategies: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Trading Signal Endpoints
@router.post("/strategies/{strategy_id}/signals", response_model=BaseResponse)
async def generate_signal(
    strategy_id: UUID,
    signal_data: TradingSignalCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Generate a trading signal for a strategy
    
    - **strategy_id**: UUID of the strategy
    - **signal_data**: Signal generation data
    """
    try:
        # Ensure strategy_id matches
        signal_data.strategy_id = strategy_id
        
        service = StrategyService(db)
        signal = await service.generate_signal(signal_data)
        
        return BaseResponse(
            success=True,
            message="Trading signal generated successfully",
            data=signal
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating signal: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/strategies/{strategy_id}/signals", response_model=BaseResponse)
async def get_strategy_signals(
    strategy_id: UUID,
    limit: int = Query(100, ge=1, le=1000, description="Number of signals to return"),
    executed_only: bool = Query(False, description="Return only executed signals"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get trading signals for a strategy
    
    - **strategy_id**: UUID of the strategy
    - **limit**: Maximum number of signals to return
    - **executed_only**: If true, return only executed signals
    """
    try:
        service = StrategyService(db)
        signals = await service.get_strategy_signals(strategy_id, limit, executed_only)
        
        return BaseResponse(
            success=True,
            message="Strategy signals retrieved successfully",
            data=signals
        )
    
    except Exception as e:
        logger.error(f"Error getting strategy signals: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Backtest Endpoints
@router.post("/strategies/{strategy_id}/backtests", response_model=BaseResponse)
async def create_backtest(
    strategy_id: UUID,
    backtest_data: BacktestCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new backtest for a strategy
    
    - **strategy_id**: UUID of the strategy
    - **backtest_data**: Backtest configuration
    """
    try:
        # Ensure strategy_id matches
        backtest_data.strategy_id = strategy_id
        
        service = StrategyService(db)
        backtest = await service.create_backtest(backtest_data)
        
        return BaseResponse(
            success=True,
            message="Backtest created successfully",
            data=backtest
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating backtest: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/backtests/{backtest_id}/run", response_model=BaseResponse)
async def run_backtest(
    backtest_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Run a backtest
    
    - **backtest_id**: UUID of the backtest to run
    """
    try:
        service = StrategyService(db)
        
        # Run backtest in background
        background_tasks.add_task(service.run_backtest, backtest_id)
        
        return BaseResponse(
            success=True,
            message="Backtest started successfully",
            data=None
        )
    
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting backtest {backtest_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/backtests/{backtest_id}", response_model=BaseResponse)
async def get_backtest(
    backtest_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get backtest results
    
    - **backtest_id**: UUID of the backtest
    """
    try:
        service = StrategyService(db)
        backtest = await service.get_by_id(backtest_id)
        
        if not backtest:
            raise HTTPException(status_code=404, detail="Backtest not found")
        
        return BaseResponse(
            success=True,
            message="Backtest retrieved successfully",
            data=BacktestResponse.from_orm(backtest)
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting backtest {backtest_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Performance Analytics Endpoints
@router.get("/strategies/{strategy_id}/performance", response_model=BaseResponse)
async def get_strategy_performance(
    strategy_id: UUID,
    period_type: str = Query("daily", description="Period type (daily, weekly, monthly)"),
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get strategy performance metrics
    
    - **strategy_id**: UUID of the strategy
    - **period_type**: Period type (daily, weekly, monthly)
    - **days**: Number of days to look back
    """
    try:
        service = StrategyService(db)
        performance = await service.get_strategy_performance(strategy_id, period_type, days)
        
        return BaseResponse(
            success=True,
            message="Strategy performance retrieved successfully",
            data=performance
        )
    
    except Exception as e:
        logger.error(f"Error getting strategy performance: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/strategies/{strategy_id}/metrics", response_model=BaseResponse)
async def get_strategy_metrics(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get comprehensive strategy metrics
    
    - **strategy_id**: UUID of the strategy
    """
    try:
        service = StrategyService(db)
        metrics = await service.calculate_strategy_metrics(strategy_id)
        
        return BaseResponse(
            success=True,
            message="Strategy metrics calculated successfully",
            data=metrics
        )
    
    except Exception as e:
        logger.error(f"Error calculating strategy metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Parameter Optimization Endpoints
@router.post("/strategies/optimize", response_model=BaseResponse)
async def optimize_strategy_parameters(
    optimization_request: OptimizationRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Optimize strategy parameters
    
    - **optimization_request**: Optimization configuration
    """
    try:
        service = StrategyService(db)
        
        # Run optimization in background
        result = await service.optimize_strategy_parameters(optimization_request)
        
        return BaseResponse(
            success=True,
            message="Parameter optimization completed successfully",
            data=result
        )
    
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except TradingSystemException as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error optimizing strategy parameters: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Dashboard Endpoint
@router.get("/dashboard", response_model=BaseResponse)
async def get_strategy_dashboard(
    db: AsyncSession = Depends(get_db)
):
    """
    Get strategy dashboard summary
    
    Returns comprehensive dashboard data including:
    - Strategy counts and status
    - Recent signals and trades
    - Performance summaries
    - Active backtests
    """
    try:
        service = StrategyService(db)
        dashboard = await service.get_strategy_dashboard()
        
        return BaseResponse(
            success=True,
            message="Strategy dashboard retrieved successfully",
            data=dashboard
        )
    
    except Exception as e:
        logger.error(f"Error getting strategy dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Health Check Endpoint
@router.get("/health", response_model=BaseResponse)
async def strategy_health_check(
    db: AsyncSession = Depends(get_db)
):
    """
    Strategy service health check
    
    Returns system health information including:
    - Active strategies count
    - Recent signal activity
    - System status
    """
    try:
        service = StrategyService(db)
        
        # Get basic health metrics
        active_strategies = await service.get_active_strategies()
        
        health_data = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "active_strategies": len(active_strategies),
            "service": "strategy_service",
            "version": "1.0.0"
        }
        
        return BaseResponse(
            success=True,
            message="Strategy service is healthy",
            data=health_data
        )
    
    except Exception as e:
        logger.error(f"Strategy service health check failed: {str(e)}")
        raise HTTPException(status_code=503, detail="Strategy service unhealthy")
