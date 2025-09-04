"""
Advanced Strategies API Endpoints

This module provides REST API endpoints for managing and executing
advanced trading strategies with ML integration.
"""

import logging
import time
from typing import Dict, List, Optional, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.strategies.execution.strategy_executor import StrategyExecutor
from app.services.strategy_service import StrategyService
from app.models.strategy import Strategy
from app.schemas.strategy import (
    StrategyCreate, StrategyUpdate, StrategyResponse,
    TradingSignalCreate, TradingSignalResponse
)
from app.schemas.common import DataResponse, MessageResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Global strategy executor instance
strategy_executor: Optional[StrategyExecutor] = None


async def get_strategy_executor(db: AsyncSession = Depends(get_db)) -> StrategyExecutor:
    """Get or create strategy executor instance"""
    global strategy_executor
    
    if strategy_executor is None:
        strategy_executor = StrategyExecutor(db)
        await strategy_executor.initialize()
    
    return strategy_executor


@router.post("/strategies", response_model=DataResponse[StrategyResponse])
async def create_advanced_strategy(
    strategy_data: StrategyCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """
    Create a new advanced trading strategy
    
    Supports:
    - trend_following: Enhanced trend following with ML predictions
    - market_making: Sophisticated market making with inventory management
    - enhanced_mean_reversion: Mean reversion with statistical analysis
    """
    try:
        # Create strategy in database
        strategy_service = StrategyService()
        strategy = await strategy_service.create(db, strategy_data)
        
        if not strategy:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to create strategy"
            )
        
        # Commit the transaction to ensure strategy is persisted
        await db.commit()
        
        # Register strategy with executor
        success = await executor.register_strategy(strategy)
        
        if not success:
            # Clean up database entry if registration failed
            await strategy_service.delete(db, strategy.id)
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to register strategy with executor"
            )
        
        logger.info(f"Created advanced strategy: {strategy.name} ({strategy.strategy_type})")
        
        return DataResponse(
            success=True,
            data=StrategyResponse.from_orm(strategy),
            message=f"Advanced strategy '{strategy.name}' created successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating advanced strategy: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/strategies", response_model=DataResponse[List[StrategyResponse]])
async def get_advanced_strategies(
    skip: int = 0,
    limit: int = 100,
    strategy_type: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get list of advanced strategies with filtering"""
    try:
        strategy_service = StrategyService()
        
        # Build filters
        filters = {}
        if strategy_type:
            filters['strategy_type'] = strategy_type
        if is_active is not None:
            filters['is_active'] = is_active
        
        strategies = await strategy_service.get_multi(
            db, skip=skip, limit=limit, filters=filters
        )
        total = await strategy_service.count(db, filters=filters)
        
        return DataResponse(
            success=True,
            data=[StrategyResponse.from_orm(strategy) for strategy in strategies],
            message=f"Retrieved {len(strategies)} strategies",
            timestamp=time.time(),
            metadata={"total": total, "skip": skip, "limit": limit}
        )
        
    except Exception as e:
        logger.error(f"Error getting advanced strategies: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/strategies/{strategy_id}", response_model=DataResponse[StrategyResponse])
async def get_advanced_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get specific advanced strategy by ID"""
    try:
        strategy_service = StrategyService()
        strategy = await strategy_service.get(db, strategy_id)
        
        if not strategy:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Strategy with ID {strategy_id} not found"
            )
        
        return DataResponse(
            success=True,
            data=StrategyResponse.from_orm(strategy),
            message="Strategy retrieved successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting advanced strategy {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.put("/strategies/{strategy_id}", response_model=DataResponse[StrategyResponse])
async def update_advanced_strategy(
    strategy_id: UUID,
    strategy_data: StrategyUpdate,
    db: AsyncSession = Depends(get_db),
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Update advanced strategy configuration"""
    try:
        strategy_service = StrategyService()
        strategy = await strategy_service.update(db, strategy_id, strategy_data)
        
        if not strategy:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Strategy with ID {strategy_id} not found"
            )
        
        # Re-register strategy with executor if it's active
        if strategy.is_active and strategy_id in executor.active_strategies:
            await executor.unregister_strategy(strategy_id)
            await executor.register_strategy(strategy)
        
        return DataResponse(
            success=True,
            data=StrategyResponse.from_orm(strategy),
            message="Strategy updated successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating advanced strategy {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.delete("/strategies/{strategy_id}", response_model=MessageResponse)
async def delete_advanced_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db),
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Delete advanced strategy"""
    try:
        # Unregister from executor first
        await executor.unregister_strategy(strategy_id)
        
        # Delete from database
        strategy_service = StrategyService()
        success = await strategy_service.delete(db, strategy_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Strategy with ID {strategy_id} not found"
            )
        
        return MessageResponse(
            success=True,
            message="Strategy deleted successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting advanced strategy {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/strategies/{strategy_id}/start", response_model=MessageResponse)
async def start_advanced_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db),
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Start executing an advanced strategy"""
    try:
        if strategy_id not in executor.active_strategies:
            # Load strategy from database and register
            strategy_service = StrategyService()
            strategy = await strategy_service.get(db, strategy_id)
            
            if not strategy:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Strategy with ID {strategy_id} not found"
                )
            
            success = await executor.register_strategy(strategy)
            if not success:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to register strategy"
                )
        
        # Start the strategy
        strategy = executor.active_strategies[strategy_id]
        success = await strategy.start()
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to start strategy"
            )
        
        # Update database status
        strategy_service = StrategyService()
        await strategy_service.update(db, strategy_id, StrategyUpdate(is_active=True))
        
        return MessageResponse(
            success=True,
            message=f"Strategy '{strategy.name}' started successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting advanced strategy {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/strategies/{strategy_id}/stop", response_model=MessageResponse)
async def stop_advanced_strategy(
    strategy_id: UUID,
    db: AsyncSession = Depends(get_db),
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Stop executing an advanced strategy"""
    try:
        if strategy_id not in executor.active_strategies:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Strategy is not currently active"
            )
        
        # Stop the strategy
        strategy = executor.active_strategies[strategy_id]
        success = await strategy.stop()
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to stop strategy"
            )
        
        # Update database status
        strategy_service = StrategyService()
        await strategy_service.update(db, strategy_id, StrategyUpdate(is_active=False))
        
        return MessageResponse(
            success=True,
            message=f"Strategy '{strategy.name}' stopped successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error stopping advanced strategy {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/strategies/{strategy_id}/status", response_model=DataResponse[Dict[str, Any]])
async def get_advanced_strategy_status(
    strategy_id: UUID,
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Get detailed status of an advanced strategy"""
    try:
        if strategy_id not in executor.active_strategies:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Strategy is not currently active"
            )
        
        strategy = executor.active_strategies[strategy_id]
        status_data = await strategy.get_strategy_status()
        
        return DataResponse(
            success=True,
            data=status_data,
            message="Strategy status retrieved successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting advanced strategy status {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/executor/start", response_model=MessageResponse)
async def start_strategy_executor(
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Start the strategy execution engine"""
    try:
        success = await executor.start_execution()
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to start strategy executor"
            )
        
        return MessageResponse(
            success=True,
            message="Strategy executor started successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting strategy executor: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/executor/stop", response_model=MessageResponse)
async def stop_strategy_executor(
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Stop the strategy execution engine"""
    try:
        success = await executor.stop_execution()
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to stop strategy executor"
            )
        
        return MessageResponse(
            success=True,
            message="Strategy executor stopped successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error stopping strategy executor: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/executor/status", response_model=DataResponse[Dict[str, Any]])
async def get_executor_status(
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Get strategy executor status and statistics"""
    try:
        status_data = await executor.get_execution_status()
        
        return DataResponse(
            success=True,
            data=status_data,
            message="Executor status retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        logger.error(f"Error getting executor status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.put("/executor/config", response_model=MessageResponse)
async def update_executor_config(
    config: Dict[str, Any],
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Update strategy executor configuration"""
    try:
        success = await executor.update_configuration(config)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to update executor configuration"
            )
        
        return MessageResponse(
            success=True,
            message="Executor configuration updated successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating executor config: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/strategy-types", response_model=DataResponse[Dict[str, str]])
async def get_available_strategy_types(
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Get available advanced strategy types"""
    try:
        strategy_types = executor.get_strategy_registry()
        
        return DataResponse(
            success=True,
            data=strategy_types,
            message="Available strategy types retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        logger.error(f"Error getting strategy types: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/executor/emergency-stop", response_model=MessageResponse)
async def emergency_stop_all_strategies(
    executor: StrategyExecutor = Depends(get_strategy_executor)
):
    """Emergency stop all strategy execution"""
    try:
        success = await executor.emergency_stop()
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to execute emergency stop"
            )
        
        return MessageResponse(
            success=True,
            message="Emergency stop executed successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error executing emergency stop: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/strategies/{strategy_id}/signals", response_model=DataResponse[List[TradingSignalResponse]])
async def get_strategy_signals(
    strategy_id: UUID,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """Get recent trading signals from a strategy"""
    try:
        # This would integrate with a signal storage service
        # For now, return empty list as signals are processed in real-time
        
        return DataResponse(
            success=True,
            data=[],
            message="Strategy signals retrieved successfully",
            timestamp=time.time(),
            metadata={"total": 0, "skip": skip, "limit": limit}
        )
        
    except Exception as e:
        logger.error(f"Error getting strategy signals {strategy_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/health", response_model=MessageResponse)
async def advanced_strategies_health():
    """Health check for advanced strategies module"""
    try:
        return MessageResponse(
            success=True,
            message="Advanced strategies module is healthy",
            timestamp=time.time()
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Health check failed: {str(e)}"
        )
