"""
Strategy Service

This module provides business logic for the trading strategy framework,
including strategy management, signal generation, backtesting, and performance analytics.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
import numpy as np
import pandas as pd
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    ValidationException, PositionNotFoundException, ExecutionException, 
    TradingSystemException
)
from app.models.strategy import (
    Strategy, TradingSignal, Backtest, StrategyPerformance, 
    StrategyParameter, StrategyStatus, SignalType, BacktestStatus
)
from app.models.trading import Trade
from app.models.market_data import TickData, OHLCVData
from app.schemas.strategy import (
    StrategyCreate, StrategyUpdate, StrategyResponse,
    TradingSignalCreate, TradingSignalResponse,
    BacktestCreate, BacktestResponse,
    StrategyPerformanceCreate, StrategyPerformanceResponse,
    OptimizationRequest, OptimizationResult,
    StrategyDashboard
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class StrategyService(BaseService[Strategy, StrategyCreate, StrategyUpdate]):
    """
    Strategy Service
    
    Handles all strategy-related business logic including CRUD operations,
    strategy execution, signal generation, and performance tracking.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(Strategy, db)

    async def create_strategy(self, strategy_data: StrategyCreate) -> StrategyResponse:
        """
        Create a new trading strategy
        
        Args:
            strategy_data: Strategy creation data
            
        Returns:
            Created strategy response
            
        Raises:
            ValidationError: If strategy data is invalid
            BusinessLogicError: If strategy name already exists
        """
        try:
            # Check if strategy name already exists
            existing = await self.db.execute(
                select(Strategy).where(Strategy.name == strategy_data.name)
            )
            if existing.scalar_one_or_none():
                raise ExecutionException(f"Strategy with name '{strategy_data.name}' already exists")

            # Validate strategy parameters
            await self._validate_strategy_parameters(strategy_data.parameters, strategy_data.strategy_type)

            # Create strategy
            strategy = Strategy(**strategy_data.dict())
            self.db.add(strategy)
            await self.db.commit()
            await self.db.refresh(strategy)

            logger.info(f"Created strategy: {strategy.name} (ID: {strategy.id})")
            return StrategyResponse.from_orm(strategy)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error creating strategy: {str(e)}")
            raise

    async def update_strategy(self, strategy_id: UUID, strategy_data: StrategyUpdate) -> StrategyResponse:
        """
        Update an existing strategy
        
        Args:
            strategy_id: Strategy ID
            strategy_data: Strategy update data
            
        Returns:
            Updated strategy response
            
        Raises:
            NotFoundError: If strategy not found
            ValidationError: If update data is invalid
        """
        try:
            strategy = await self.get_by_id(strategy_id)
            if not strategy:
                raise PositionNotFoundException(f"Strategy with ID {strategy_id} not found")

            # Update fields
            update_data = strategy_data.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(strategy, field, value)

            strategy.updated_at = datetime.utcnow()
            await self.db.commit()
            await self.db.refresh(strategy)

            logger.info(f"Updated strategy: {strategy.name} (ID: {strategy.id})")
            return StrategyResponse.from_orm(strategy)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error updating strategy {strategy_id}: {str(e)}")
            raise

    async def activate_strategy(self, strategy_id: UUID) -> StrategyResponse:
        """
        Activate a strategy for live trading
        
        Args:
            strategy_id: Strategy ID
            
        Returns:
            Updated strategy response
        """
        try:
            strategy = await self.get_by_id(strategy_id)
            if not strategy:
                raise PositionNotFoundException(f"Strategy with ID {strategy_id} not found")

            # Validate strategy is ready for activation
            await self._validate_strategy_for_activation(strategy)

            strategy.status = StrategyStatus.ACTIVE
            strategy.updated_at = datetime.utcnow()
            await self.db.commit()

            logger.info(f"Activated strategy: {strategy.name} (ID: {strategy.id})")
            return StrategyResponse.from_orm(strategy)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error activating strategy {strategy_id}: {str(e)}")
            raise

    async def deactivate_strategy(self, strategy_id: UUID) -> StrategyResponse:
        """
        Deactivate a strategy
        
        Args:
            strategy_id: Strategy ID
            
        Returns:
            Updated strategy response
        """
        try:
            strategy = await self.get_by_id(strategy_id)
            if not strategy:
                raise PositionNotFoundException(f"Strategy with ID {strategy_id} not found")

            strategy.status = StrategyStatus.INACTIVE
            strategy.updated_at = datetime.utcnow()
            await self.db.commit()

            logger.info(f"Deactivated strategy: {strategy.name} (ID: {strategy.id})")
            return StrategyResponse.from_orm(strategy)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error deactivating strategy {strategy_id}: {str(e)}")
            raise

    async def get_active_strategies(self) -> List[StrategyResponse]:
        """
        Get all active strategies
        
        Returns:
            List of active strategies
        """
        try:
            result = await self.db.execute(
                select(Strategy).where(Strategy.status == StrategyStatus.ACTIVE)
            )
            strategies = result.scalars().all()
            return [StrategyResponse.from_orm(strategy) for strategy in strategies]

        except Exception as e:
            logger.error(f"Error getting active strategies: {str(e)}")
            raise TradingSystemException("Failed to retrieve active strategies")

    async def generate_signal(self, signal_data: TradingSignalCreate) -> TradingSignalResponse:
        """
        Generate a trading signal for a strategy
        
        Args:
            signal_data: Signal creation data
            
        Returns:
            Created signal response
        """
        try:
            # Validate strategy exists and is active
            strategy = await self.get_by_id(signal_data.strategy_id)
            if not strategy:
                raise PositionNotFoundException(f"Strategy with ID {signal_data.strategy_id} not found")

            if strategy.status != StrategyStatus.ACTIVE:
                raise ExecutionException("Cannot generate signals for inactive strategy")

            # Create signal
            signal = TradingSignal(**signal_data.dict())
            self.db.add(signal)

            # Update strategy last signal time
            strategy.last_signal_at = datetime.utcnow()
            
            await self.db.commit()
            await self.db.refresh(signal)

            logger.info(f"Generated signal for strategy {strategy.name}: {signal.symbol} {signal.signal_type}")
            return TradingSignalResponse.from_orm(signal)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error generating signal: {str(e)}")
            raise

    async def get_strategy_signals(
        self, 
        strategy_id: UUID, 
        limit: int = 100,
        executed_only: bool = False
    ) -> List[TradingSignalResponse]:
        """
        Get signals for a strategy
        
        Args:
            strategy_id: Strategy ID
            limit: Maximum number of signals to return
            executed_only: If True, return only executed signals
            
        Returns:
            List of trading signals
        """
        try:
            query = select(TradingSignal).where(TradingSignal.strategy_id == strategy_id)
            
            if executed_only:
                query = query.where(TradingSignal.is_executed == True)
            
            query = query.order_by(desc(TradingSignal.created_at)).limit(limit)
            
            result = await self.db.execute(query)
            signals = result.scalars().all()
            
            return [TradingSignalResponse.from_orm(signal) for signal in signals]

        except Exception as e:
            logger.error(f"Error getting strategy signals: {str(e)}")
            raise TradingSystemException("Failed to retrieve strategy signals")

    async def create_backtest(self, backtest_data: BacktestCreate) -> BacktestResponse:
        """
        Create a new backtest
        
        Args:
            backtest_data: Backtest creation data
            
        Returns:
            Created backtest response
        """
        try:
            # Validate strategy exists
            strategy = await self.get_by_id(backtest_data.strategy_id)
            if not strategy:
                raise PositionNotFoundException(f"Strategy with ID {backtest_data.strategy_id} not found")

            # Create backtest
            backtest = Backtest(**backtest_data.dict())
            self.db.add(backtest)
            await self.db.commit()
            await self.db.refresh(backtest)

            logger.info(f"Created backtest: {backtest.name} for strategy {strategy.name}")
            return BacktestResponse.from_orm(backtest)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error creating backtest: {str(e)}")
            raise

    async def run_backtest(self, backtest_id: UUID) -> BacktestResponse:
        """
        Run a backtest (simplified implementation)
        
        Args:
            backtest_id: Backtest ID
            
        Returns:
            Updated backtest with results
        """
        try:
            # Get backtest
            result = await self.db.execute(
                select(Backtest).options(selectinload(Backtest.strategy)).where(Backtest.id == backtest_id)
            )
            backtest = result.scalar_one_or_none()
            if not backtest:
                raise PositionNotFoundException(f"Backtest with ID {backtest_id} not found")

            # Update status to running
            backtest.status = BacktestStatus.RUNNING
            backtest.started_at = datetime.utcnow()
            await self.db.commit()

            try:
                # Run backtest simulation (simplified)
                results = await self._run_backtest_simulation(backtest)
                
                # Update backtest with results
                for key, value in results.items():
                    setattr(backtest, key, value)
                
                backtest.status = BacktestStatus.COMPLETED
                backtest.completed_at = datetime.utcnow()
                backtest.progress = Decimal("100")
                
                await self.db.commit()
                await self.db.refresh(backtest)

                logger.info(f"Completed backtest: {backtest.name}")
                return BacktestResponse.from_orm(backtest)

            except Exception as e:
                backtest.status = BacktestStatus.FAILED
                backtest.error_message = str(e)
                await self.db.commit()
                raise

        except Exception as e:
            logger.error(f"Error running backtest {backtest_id}: {str(e)}")
            raise

    async def get_strategy_performance(
        self, 
        strategy_id: UUID, 
        period_type: str = "daily",
        days: int = 30
    ) -> List[StrategyPerformanceResponse]:
        """
        Get strategy performance metrics
        
        Args:
            strategy_id: Strategy ID
            period_type: Period type (daily, weekly, monthly)
            days: Number of days to look back
            
        Returns:
            List of performance metrics
        """
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            result = await self.db.execute(
                select(StrategyPerformance)
                .where(
                    and_(
                        StrategyPerformance.strategy_id == strategy_id,
                        StrategyPerformance.period_type == period_type,
                        StrategyPerformance.date >= start_date
                    )
                )
                .order_by(StrategyPerformance.date)
            )
            
            performance_records = result.scalars().all()
            return [StrategyPerformanceResponse.from_orm(record) for record in performance_records]

        except Exception as e:
            logger.error(f"Error getting strategy performance: {str(e)}")
            raise TradingSystemException("Failed to retrieve strategy performance")

    async def calculate_strategy_metrics(self, strategy_id: UUID) -> Dict[str, Any]:
        """
        Calculate comprehensive strategy metrics
        
        Args:
            strategy_id: Strategy ID
            
        Returns:
            Dictionary of calculated metrics
        """
        try:
            # Get strategy trades
            trades_result = await self.db.execute(
                select(Trade).where(Trade.strategy_id == strategy_id)
            )
            trades = trades_result.scalars().all()

            if not trades:
                return {
                    "total_trades": 0,
                    "win_rate": 0,
                    "total_pnl": 0,
                    "sharpe_ratio": None,
                    "max_drawdown": 0
                }

            # Calculate basic metrics
            total_trades = len(trades)
            winning_trades = len([t for t in trades if t.pnl and t.pnl > 0])
            win_rate = winning_trades / total_trades if total_trades > 0 else 0
            total_pnl = sum(t.pnl for t in trades if t.pnl)

            # Calculate returns series for advanced metrics
            returns = [float(t.pnl) for t in trades if t.pnl]
            
            # Calculate Sharpe ratio (simplified)
            sharpe_ratio = None
            if len(returns) > 1:
                mean_return = np.mean(returns)
                std_return = np.std(returns)
                if std_return > 0:
                    sharpe_ratio = mean_return / std_return

            # Calculate maximum drawdown
            cumulative_pnl = np.cumsum(returns) if returns else [0]
            running_max = np.maximum.accumulate(cumulative_pnl)
            drawdown = (cumulative_pnl - running_max) / np.maximum(running_max, 1)
            max_drawdown = abs(min(drawdown)) if len(drawdown) > 0 else 0

            return {
                "total_trades": total_trades,
                "winning_trades": winning_trades,
                "win_rate": win_rate,
                "total_pnl": float(total_pnl),
                "sharpe_ratio": float(sharpe_ratio) if sharpe_ratio else None,
                "max_drawdown": float(max_drawdown),
                "avg_trade_pnl": float(total_pnl / total_trades) if total_trades > 0 else 0
            }

        except Exception as e:
            logger.error(f"Error calculating strategy metrics: {str(e)}")
            raise TradingSystemException("Failed to calculate strategy metrics")

    async def get_strategy_dashboard(self) -> StrategyDashboard:
        """
        Get strategy dashboard summary
        
        Returns:
            Strategy dashboard data
        """
        try:
            # Get strategy counts
            total_strategies_result = await self.db.execute(select(func.count(Strategy.id)))
            total_strategies = total_strategies_result.scalar()

            active_strategies_result = await self.db.execute(
                select(func.count(Strategy.id)).where(Strategy.status == StrategyStatus.ACTIVE)
            )
            active_strategies = active_strategies_result.scalar()

            # Get today's signals and trades
            today = datetime.utcnow().date()
            signals_today_result = await self.db.execute(
                select(func.count(TradingSignal.id))
                .where(func.date(TradingSignal.created_at) == today)
            )
            total_signals_today = signals_today_result.scalar()

            # Get top performing strategies
            top_strategies_result = await self.db.execute(
                select(Strategy)
                .where(Strategy.status == StrategyStatus.ACTIVE)
                .order_by(desc(Strategy.total_pnl))
                .limit(5)
            )
            top_strategies = [StrategyResponse.from_orm(s) for s in top_strategies_result.scalars().all()]

            # Get recent signals
            recent_signals_result = await self.db.execute(
                select(TradingSignal)
                .order_by(desc(TradingSignal.created_at))
                .limit(10)
            )
            recent_signals = [TradingSignalResponse.from_orm(s) for s in recent_signals_result.scalars().all()]

            # Get active backtests
            active_backtests_result = await self.db.execute(
                select(Backtest)
                .where(Backtest.status.in_([BacktestStatus.RUNNING, BacktestStatus.PENDING]))
                .order_by(desc(Backtest.created_at))
                .limit(5)
            )
            active_backtests = [BacktestResponse.from_orm(b) for b in active_backtests_result.scalars().all()]

            return StrategyDashboard(
                total_strategies=total_strategies,
                active_strategies=active_strategies,
                total_signals_today=total_signals_today,
                total_trades_today=0,  # Would need to implement trade counting
                total_pnl_today=Decimal("0"),  # Would need to implement P&L calculation
                top_strategies=top_strategies,
                recent_signals=recent_signals,
                active_backtests=active_backtests,
                overall_win_rate=Decimal("0"),  # Would need to calculate
                overall_sharpe_ratio=None,
                total_portfolio_value=Decimal("0")  # Would need to calculate
            )

        except Exception as e:
            logger.error(f"Error getting strategy dashboard: {str(e)}")
            raise TradingSystemException("Failed to retrieve strategy dashboard")

    async def optimize_strategy_parameters(self, optimization_request: OptimizationRequest) -> OptimizationResult:
        """
        Optimize strategy parameters (simplified implementation)
        
        Args:
            optimization_request: Optimization configuration
            
        Returns:
            Optimization results
        """
        try:
            # This is a simplified implementation
            # In a real system, this would run comprehensive parameter optimization
            
            optimization_id = UUID()
            started_at = datetime.utcnow()
            
            # Simulate optimization process
            await asyncio.sleep(1)  # Simulate processing time
            
            # Return mock results
            return OptimizationResult(
                strategy_id=optimization_request.strategy_id,
                optimization_id=optimization_id,
                best_parameters={"param1": 10, "param2": 0.5},
                best_performance=Decimal("1500.00"),
                total_iterations=optimization_request.max_iterations,
                completed_iterations=optimization_request.max_iterations,
                optimization_time=1.0,
                performance_metrics={
                    "total_return": Decimal("1500.00"),
                    "sharpe_ratio": Decimal("1.25"),
                    "max_drawdown": Decimal("0.15")
                },
                parameter_sensitivity={
                    "param1": Decimal("0.8"),
                    "param2": Decimal("0.6")
                },
                started_at=started_at,
                completed_at=datetime.utcnow(),
                status="completed"
            )

        except Exception as e:
            logger.error(f"Error optimizing strategy parameters: {str(e)}")
            raise TradingSystemException("Failed to optimize strategy parameters")

    # Private helper methods
    async def _validate_strategy_parameters(self, parameters: Dict[str, Any], strategy_type: str) -> None:
        """Validate strategy parameters based on strategy type"""
        # This would contain strategy-type specific validation logic
        # For now, just basic validation
        if not isinstance(parameters, dict):
            raise ValidationException("Parameters must be a dictionary")

    async def _validate_strategy_for_activation(self, strategy: Strategy) -> None:
        """Validate that a strategy is ready for activation"""
        if not strategy.symbols:
            raise ValidationException("Strategy must have at least one symbol")
        
        if not strategy.timeframes:
            raise ValidationException("Strategy must have at least one timeframe")
        
        if not strategy.parameters:
            raise ValidationException("Strategy must have parameters configured")

    async def _run_backtest_simulation(self, backtest: Backtest) -> Dict[str, Any]:
        """
        Run backtest simulation (simplified implementation)
        
        This is a placeholder for the actual backtesting engine.
        In a real implementation, this would:
        1. Load historical data for the specified period and symbols
        2. Run the strategy logic against historical data
        3. Calculate performance metrics
        4. Return comprehensive results
        """
        # Simulate backtest processing
        await asyncio.sleep(2)
        
        # Return mock results
        return {
            "total_trades": 150,
            "winning_trades": 90,
            "losing_trades": 60,
            "win_rate": Decimal("0.60"),
            "total_return": Decimal("15000.00"),
            "total_return_pct": Decimal("0.15"),
            "max_drawdown": Decimal("0.08"),
            "max_drawdown_duration": 5,
            "sharpe_ratio": Decimal("1.45"),
            "sortino_ratio": Decimal("1.68"),
            "calmar_ratio": Decimal("1.88"),
            "avg_trade_return": Decimal("100.00"),
            "avg_winning_trade": Decimal("250.00"),
            "avg_losing_trade": Decimal("-150.00"),
            "largest_winning_trade": Decimal("800.00"),
            "largest_losing_trade": Decimal("-400.00"),
            "avg_trade_duration": Decimal("24.5"),
            "avg_time_in_market": Decimal("0.65")
        }
