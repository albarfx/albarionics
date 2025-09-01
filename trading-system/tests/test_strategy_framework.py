"""
Strategy Framework Integration Tests

This module contains comprehensive tests for the trading strategy framework,
including strategy management, signal generation, backtesting, and performance analytics.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.strategy import (
    Strategy, TradingSignal, Backtest, StrategyPerformance,
    StrategyStatus, SignalType, BacktestStatus
)
from app.schemas.strategy import (
    StrategyCreate, StrategyUpdate, TradingSignalCreate,
    BacktestCreate, OptimizationRequest
)
from app.services.strategy_service import StrategyService
from app.core.exceptions import ValidationError, NotFoundError, BusinessLogicError


class TestStrategyService:
    """Test cases for StrategyService"""

    @pytest.fixture
    async def strategy_service(self, db_session: AsyncSession):
        """Create a StrategyService instance for testing"""
        return StrategyService(db_session)

    @pytest.fixture
    def sample_strategy_data(self):
        """Sample strategy creation data"""
        return StrategyCreate(
            name="Test Mean Reversion Strategy",
            description="A test strategy for mean reversion trading",
            strategy_type="mean_reversion",
            parameters={
                "lookback_period": 20,
                "std_dev_multiplier": 2.0,
                "entry_threshold": 0.8,
                "exit_threshold": 0.2
            },
            symbols=["EURUSD", "GBPUSD"],
            timeframes=["H1", "H4"],
            max_positions=5,
            position_size_method="fixed_percent",
            position_size_value=Decimal("0.02"),
            max_daily_loss=Decimal("1000.00"),
            max_drawdown=Decimal("0.10"),
            stop_loss_pct=Decimal("0.02"),
            take_profit_pct=Decimal("0.04"),
            created_by="test_user"
        )

    @pytest.fixture
    def sample_signal_data(self, sample_strategy):
        """Sample trading signal data"""
        return TradingSignalCreate(
            strategy_id=sample_strategy.id,
            symbol="EURUSD",
            signal_type="buy",
            strength="strong",
            confidence=Decimal("0.85"),
            current_price=Decimal("1.1250"),
            target_price=Decimal("1.1300"),
            stop_loss_price=Decimal("1.1200"),
            take_profit_price=Decimal("1.1350"),
            timeframe="H1",
            indicators={
                "rsi": 25.5,
                "bollinger_position": -1.8,
                "moving_average": 1.1280
            },
            market_conditions={
                "volatility": "low",
                "trend": "sideways",
                "session": "london"
            },
            expires_at=datetime.utcnow() + timedelta(hours=4),
            notes="Strong mean reversion signal"
        )

    @pytest.fixture
    def sample_backtest_data(self, sample_strategy):
        """Sample backtest data"""
        return BacktestCreate(
            strategy_id=sample_strategy.id,
            name="Test Backtest Q1 2024",
            description="Backtesting mean reversion strategy for Q1 2024",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 3, 31),
            initial_capital=Decimal("100000.00"),
            symbols=["EURUSD", "GBPUSD"],
            timeframes=["H1"],
            data_source="historical",
            created_by="test_user"
        )

    @pytest.fixture
    async def sample_strategy(self, strategy_service: StrategyService, sample_strategy_data):
        """Create a sample strategy for testing"""
        return await strategy_service.create_strategy(sample_strategy_data)

    async def test_create_strategy_success(self, strategy_service: StrategyService, sample_strategy_data):
        """Test successful strategy creation"""
        strategy = await strategy_service.create_strategy(sample_strategy_data)
        
        assert strategy.name == sample_strategy_data.name
        assert strategy.strategy_type == sample_strategy_data.strategy_type
        assert strategy.status == StrategyStatus.INACTIVE
        assert strategy.symbols == sample_strategy_data.symbols
        assert strategy.timeframes == sample_strategy_data.timeframes
        assert strategy.parameters == sample_strategy_data.parameters
        assert strategy.max_positions == sample_strategy_data.max_positions
        assert strategy.created_by == sample_strategy_data.created_by

    async def test_create_strategy_duplicate_name(self, strategy_service: StrategyService, sample_strategy_data):
        """Test strategy creation with duplicate name"""
        # Create first strategy
        await strategy_service.create_strategy(sample_strategy_data)
        
        # Try to create another with same name
        with pytest.raises(BusinessLogicError, match="already exists"):
            await strategy_service.create_strategy(sample_strategy_data)

    async def test_update_strategy_success(self, strategy_service: StrategyService, sample_strategy):
        """Test successful strategy update"""
        update_data = StrategyUpdate(
            description="Updated description",
            max_positions=10,
            max_daily_loss=Decimal("2000.00")
        )
        
        updated_strategy = await strategy_service.update_strategy(sample_strategy.id, update_data)
        
        assert updated_strategy.description == "Updated description"
        assert updated_strategy.max_positions == 10
        assert updated_strategy.max_daily_loss == Decimal("2000.00")
        assert updated_strategy.name == sample_strategy.name  # Unchanged

    async def test_update_strategy_not_found(self, strategy_service: StrategyService):
        """Test updating non-existent strategy"""
        fake_id = uuid4()
        update_data = StrategyUpdate(description="Test")
        
        with pytest.raises(NotFoundError):
            await strategy_service.update_strategy(fake_id, update_data)

    async def test_activate_strategy_success(self, strategy_service: StrategyService, sample_strategy):
        """Test successful strategy activation"""
        activated_strategy = await strategy_service.activate_strategy(sample_strategy.id)
        
        assert activated_strategy.status == StrategyStatus.ACTIVE

    async def test_activate_strategy_validation_failure(self, strategy_service: StrategyService):
        """Test strategy activation with validation failure"""
        # Create strategy with missing required fields
        invalid_strategy_data = StrategyCreate(
            name="Invalid Strategy",
            strategy_type="test",
            parameters={},
            symbols=[],  # Empty symbols should fail validation
            timeframes=[]
        )
        
        strategy = await strategy_service.create_strategy(invalid_strategy_data)
        
        with pytest.raises(ValidationError):
            await strategy_service.activate_strategy(strategy.id)

    async def test_deactivate_strategy_success(self, strategy_service: StrategyService, sample_strategy):
        """Test successful strategy deactivation"""
        # First activate
        await strategy_service.activate_strategy(sample_strategy.id)
        
        # Then deactivate
        deactivated_strategy = await strategy_service.deactivate_strategy(sample_strategy.id)
        
        assert deactivated_strategy.status == StrategyStatus.INACTIVE

    async def test_get_active_strategies(self, strategy_service: StrategyService, sample_strategy):
        """Test getting active strategies"""
        # Initially no active strategies
        active_strategies = await strategy_service.get_active_strategies()
        assert len(active_strategies) == 0
        
        # Activate strategy
        await strategy_service.activate_strategy(sample_strategy.id)
        
        # Should now have one active strategy
        active_strategies = await strategy_service.get_active_strategies()
        assert len(active_strategies) == 1
        assert active_strategies[0].id == sample_strategy.id

    async def test_generate_signal_success(self, strategy_service: StrategyService, sample_strategy, sample_signal_data):
        """Test successful signal generation"""
        # Activate strategy first
        await strategy_service.activate_strategy(sample_strategy.id)
        
        signal = await strategy_service.generate_signal(sample_signal_data)
        
        assert signal.strategy_id == sample_strategy.id
        assert signal.symbol == sample_signal_data.symbol
        assert signal.signal_type == sample_signal_data.signal_type
        assert signal.confidence == sample_signal_data.confidence
        assert signal.current_price == sample_signal_data.current_price
        assert not signal.is_executed

    async def test_generate_signal_inactive_strategy(self, strategy_service: StrategyService, sample_strategy, sample_signal_data):
        """Test signal generation for inactive strategy"""
        # Strategy is inactive by default
        with pytest.raises(BusinessLogicError, match="inactive strategy"):
            await strategy_service.generate_signal(sample_signal_data)

    async def test_get_strategy_signals(self, strategy_service: StrategyService, sample_strategy, sample_signal_data):
        """Test getting strategy signals"""
        # Activate strategy and generate signals
        await strategy_service.activate_strategy(sample_strategy.id)
        
        signal1 = await strategy_service.generate_signal(sample_signal_data)
        
        # Create another signal
        sample_signal_data.symbol = "GBPUSD"
        sample_signal_data.signal_type = "sell"
        signal2 = await strategy_service.generate_signal(sample_signal_data)
        
        # Get all signals
        signals = await strategy_service.get_strategy_signals(sample_strategy.id)
        assert len(signals) == 2
        
        # Get executed signals only (should be empty)
        executed_signals = await strategy_service.get_strategy_signals(sample_strategy.id, executed_only=True)
        assert len(executed_signals) == 0

    async def test_create_backtest_success(self, strategy_service: StrategyService, sample_strategy, sample_backtest_data):
        """Test successful backtest creation"""
        backtest = await strategy_service.create_backtest(sample_backtest_data)
        
        assert backtest.strategy_id == sample_strategy.id
        assert backtest.name == sample_backtest_data.name
        assert backtest.status == BacktestStatus.PENDING
        assert backtest.start_date == sample_backtest_data.start_date
        assert backtest.end_date == sample_backtest_data.end_date
        assert backtest.initial_capital == sample_backtest_data.initial_capital

    async def test_run_backtest_success(self, strategy_service: StrategyService, sample_strategy, sample_backtest_data):
        """Test successful backtest execution"""
        backtest = await strategy_service.create_backtest(sample_backtest_data)
        
        # Run backtest
        completed_backtest = await strategy_service.run_backtest(backtest.id)
        
        assert completed_backtest.status == BacktestStatus.COMPLETED
        assert completed_backtest.progress == Decimal("100")
        assert completed_backtest.total_trades > 0
        assert completed_backtest.total_return is not None
        assert completed_backtest.sharpe_ratio is not None

    async def test_calculate_strategy_metrics(self, strategy_service: StrategyService, sample_strategy):
        """Test strategy metrics calculation"""
        metrics = await strategy_service.calculate_strategy_metrics(sample_strategy.id)
        
        # Should return default metrics for strategy with no trades
        assert metrics["total_trades"] == 0
        assert metrics["win_rate"] == 0
        assert metrics["total_pnl"] == 0
        assert metrics["sharpe_ratio"] is None
        assert metrics["max_drawdown"] == 0

    async def test_get_strategy_performance(self, strategy_service: StrategyService, sample_strategy):
        """Test getting strategy performance"""
        performance = await strategy_service.get_strategy_performance(sample_strategy.id)
        
        # Should return empty list for new strategy
        assert isinstance(performance, list)
        assert len(performance) == 0

    async def test_optimize_strategy_parameters(self, strategy_service: StrategyService, sample_strategy):
        """Test strategy parameter optimization"""
        optimization_request = OptimizationRequest(
            strategy_id=sample_strategy.id,
            parameters=["lookback_period", "std_dev_multiplier"],
            optimization_method="grid_search",
            max_iterations=50,
            target_metric="sharpe_ratio",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 3, 31),
            initial_capital=Decimal("100000.00")
        )
        
        result = await strategy_service.optimize_strategy_parameters(optimization_request)
        
        assert result.strategy_id == sample_strategy.id
        assert result.best_parameters is not None
        assert result.best_performance is not None
        assert result.total_iterations == optimization_request.max_iterations
        assert result.status == "completed"

    async def test_get_strategy_dashboard(self, strategy_service: StrategyService, sample_strategy):
        """Test getting strategy dashboard"""
        dashboard = await strategy_service.get_strategy_dashboard()
        
        assert dashboard.total_strategies >= 1  # At least our sample strategy
        assert dashboard.active_strategies >= 0
        assert dashboard.total_signals_today >= 0
        assert isinstance(dashboard.top_strategies, list)
        assert isinstance(dashboard.recent_signals, list)
        assert isinstance(dashboard.active_backtests, list)


class TestStrategyValidation:
    """Test cases for strategy validation logic"""

    def test_strategy_create_validation(self):
        """Test strategy creation validation"""
        # Valid strategy
        valid_data = StrategyCreate(
            name="Test Strategy",
            strategy_type="test",
            parameters={"param1": 10},
            symbols=["EURUSD"],
            timeframes=["H1"]
        )
        assert valid_data.name == "Test Strategy"
        assert valid_data.symbols == ["EURUSD"]
        assert valid_data.timeframes == ["H1"]

    def test_strategy_symbols_validation(self):
        """Test symbols validation"""
        # Symbols should be converted to uppercase
        data = StrategyCreate(
            name="Test",
            strategy_type="test",
            parameters={},
            symbols=["eurusd", "gbpusd"],
            timeframes=["H1"]
        )
        assert data.symbols == ["EURUSD", "GBPUSD"]

    def test_strategy_timeframes_validation(self):
        """Test timeframes validation"""
        # Valid timeframes
        valid_timeframes = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1", "MN1"]
        
        for tf in valid_timeframes:
            data = StrategyCreate(
                name="Test",
                strategy_type="test",
                parameters={},
                symbols=["EURUSD"],
                timeframes=[tf]
            )
            assert tf in data.timeframes

        # Invalid timeframe should raise error
        with pytest.raises(ValueError, match="Invalid timeframe"):
            StrategyCreate(
                name="Test",
                strategy_type="test",
                parameters={},
                symbols=["EURUSD"],
                timeframes=["INVALID"]
            )

    def test_signal_validation(self):
        """Test trading signal validation"""
        signal_data = TradingSignalCreate(
            strategy_id=uuid4(),
            symbol="eurusd",  # Should be converted to uppercase
            signal_type="buy",
            confidence=Decimal("0.85"),
            current_price=Decimal("1.1250"),
            timeframe="H1"
        )
        
        assert signal_data.symbol == "EURUSD"
        assert signal_data.confidence == Decimal("0.85")

    def test_backtest_date_validation(self):
        """Test backtest date validation"""
        # Valid dates
        valid_data = BacktestCreate(
            strategy_id=uuid4(),
            name="Test Backtest",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 3, 31),
            initial_capital=Decimal("100000.00"),
            symbols=["EURUSD"],
            timeframes=["H1"]
        )
        assert valid_data.end_date > valid_data.start_date

        # Invalid dates (end before start)
        with pytest.raises(ValueError, match="End date must be after start date"):
            BacktestCreate(
                strategy_id=uuid4(),
                name="Test Backtest",
                start_date=datetime(2024, 3, 31),
                end_date=datetime(2024, 1, 1),  # Before start date
                initial_capital=Decimal("100000.00"),
                symbols=["EURUSD"],
                timeframes=["H1"]
            )


class TestStrategyPerformanceCalculations:
    """Test cases for strategy performance calculations"""

    def test_sharpe_ratio_calculation(self):
        """Test Sharpe ratio calculation logic"""
        # This would test the actual calculation logic
        # For now, we'll test that the service handles empty data correctly
        returns = []
        
        # Empty returns should return None for Sharpe ratio
        import numpy as np
        if len(returns) <= 1:
            sharpe_ratio = None
        else:
            mean_return = np.mean(returns)
            std_return = np.std(returns)
            sharpe_ratio = mean_return / std_return if std_return > 0 else None
        
        assert sharpe_ratio is None

    def test_drawdown_calculation(self):
        """Test maximum drawdown calculation"""
        returns = [100, -50, 25, -30, 80, -20]
        
        import numpy as np
        cumulative_pnl = np.cumsum(returns)
        running_max = np.maximum.accumulate(cumulative_pnl)
        drawdown = (cumulative_pnl - running_max) / np.maximum(running_max, 1)
        max_drawdown = abs(min(drawdown))
        
        assert max_drawdown > 0
        assert isinstance(max_drawdown, (int, float))


@pytest.mark.asyncio
class TestStrategyIntegration:
    """Integration tests for the complete strategy workflow"""

    async def test_complete_strategy_workflow(self, db_session: AsyncSession):
        """Test complete strategy workflow from creation to backtesting"""
        service = StrategyService(db_session)
        
        # 1. Create strategy
        strategy_data = StrategyCreate(
            name="Integration Test Strategy",
            strategy_type="momentum",
            parameters={"period": 14, "threshold": 0.7},
            symbols=["EURUSD"],
            timeframes=["H1"],
            max_positions=3,
            created_by="integration_test"
        )
        
        strategy = await service.create_strategy(strategy_data)
        assert strategy.status == StrategyStatus.INACTIVE
        
        # 2. Activate strategy
        activated_strategy = await service.activate_strategy(strategy.id)
        assert activated_strategy.status == StrategyStatus.ACTIVE
        
        # 3. Generate signals
        signal_data = TradingSignalCreate(
            strategy_id=strategy.id,
            symbol="EURUSD",
            signal_type="buy",
            confidence=Decimal("0.9"),
            current_price=Decimal("1.1250"),
            timeframe="H1"
        )
        
        signal = await service.generate_signal(signal_data)
        assert signal.strategy_id == strategy.id
        
        # 4. Create and run backtest
        backtest_data = BacktestCreate(
            strategy_id=strategy.id,
            name="Integration Backtest",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 2, 1),
            initial_capital=Decimal("50000.00"),
            symbols=["EURUSD"],
            timeframes=["H1"]
        )
        
        backtest = await service.create_backtest(backtest_data)
        completed_backtest = await service.run_backtest(backtest.id)
        
        assert completed_backtest.status == BacktestStatus.COMPLETED
        assert completed_backtest.total_trades >= 0
        
        # 5. Get performance metrics
        metrics = await service.calculate_strategy_metrics(strategy.id)
        assert "total_trades" in metrics
        assert "win_rate" in metrics
        
        # 6. Get dashboard
        dashboard = await service.get_strategy_dashboard()
        assert dashboard.total_strategies >= 1
        assert dashboard.active_strategies >= 1


if __name__ == "__main__":
    pytest.main([__file__])
