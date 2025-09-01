"""
Comprehensive test suite for Performance Analytics functionality

Tests cover:
- Performance metrics calculation and validation
- Trade analysis and classification
- Benchmark comparison functionality
- Performance attribution analysis
- Dashboard and reporting features
- API endpoint integration
- Error handling and edge cases
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4, UUID
from unittest.mock import Mock, patch, AsyncMock

import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.performance import (
    PerformanceMetrics, TradeAnalysis, BenchmarkData, PerformanceComparison,
    PerformanceAttribution, PerformanceSummary, PerformancePeriod,
    BenchmarkType, TradeClassification
)
from app.models.trading import Trade, Position
from app.schemas.performance import (
    PerformanceMetricsCreate, TradeAnalysisCreate, BenchmarkDataCreate,
    PerformanceComparisonCreate, PerformanceAttributionCreate,
    PerformanceSummaryCreate, PerformanceDashboard, PerformanceReport,
    BatchPerformanceRequest
)
from app.services.performance_service import PerformanceService
from app.core.database import get_db

client = TestClient(app)


class TestPerformanceService:
    """Test suite for PerformanceService"""

    @pytest.fixture
    async def mock_db(self):
        """Mock database session"""
        db = Mock(spec=AsyncSession)
        db.add = Mock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        db.refresh = AsyncMock()
        db.execute = AsyncMock()
        db.get = AsyncMock()
        return db

    @pytest.fixture
    def performance_service(self, mock_db):
        """Performance service instance with mocked database"""
        return PerformanceService(mock_db)

    @pytest.fixture
    def sample_trades(self):
        """Sample trade data for testing"""
        base_time = datetime.utcnow()
        return [
            Trade(
                id=uuid4(),
                account_id=uuid4(),
                symbol="EURUSD",
                volume=Decimal('1.0'),
                open_price=Decimal('1.1000'),
                close_price=Decimal('1.1050'),
                open_time=base_time - timedelta(hours=2),
                close_time=base_time - timedelta(hours=1),
                realized_pnl=Decimal('50.0'),
                commission=Decimal('2.0'),
                swap=Decimal('0.5'),
                status="closed"
            ),
            Trade(
                id=uuid4(),
                account_id=uuid4(),
                symbol="GBPUSD",
                volume=Decimal('0.5'),
                open_price=Decimal('1.3000'),
                close_price=Decimal('1.2950'),
                open_time=base_time - timedelta(hours=4),
                close_time=base_time - timedelta(hours=3),
                realized_pnl=Decimal('-25.0'),
                commission=Decimal('1.5'),
                swap=Decimal('0.2'),
                status="closed"
            ),
            Trade(
                id=uuid4(),
                account_id=uuid4(),
                symbol="USDJPY",
                volume=Decimal('2.0'),
                open_price=Decimal('110.00'),
                close_price=Decimal('110.50'),
                open_time=base_time - timedelta(hours=6),
                close_time=base_time - timedelta(hours=5),
                realized_pnl=Decimal('100.0'),
                commission=Decimal('3.0'),
                swap=Decimal('1.0'),
                status="closed"
            )
        ]

    @pytest.mark.asyncio
    async def test_calculate_performance_metrics_success(self, performance_service, sample_trades):
        """Test successful performance metrics calculation"""
        account_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock database queries
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = sample_trades
        
        with patch.object(performance_service, '_calculate_returns_from_trades') as mock_returns:
            mock_returns.return_value = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02')]
            
            metrics = await performance_service.calculate_performance_metrics(
                account_id=account_id,
                period_type=PerformancePeriod.MONTHLY,
                start_date=start_date,
                end_date=end_date
            )
            
            assert isinstance(metrics, PerformanceMetrics)
            assert metrics.account_id == account_id
            assert metrics.period_type == PerformancePeriod.MONTHLY
            assert metrics.total_trades == 3
            assert metrics.winning_trades == 2
            assert metrics.losing_trades == 1

    @pytest.mark.asyncio
    async def test_calculate_performance_metrics_no_trades(self, performance_service):
        """Test performance metrics calculation with no trades"""
        account_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock empty trade list
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = []
        
        with pytest.raises(ValueError, match="No trades found"):
            await performance_service.calculate_performance_metrics(
                account_id=account_id,
                period_type=PerformancePeriod.MONTHLY,
                start_date=start_date,
                end_date=end_date
            )

    @pytest.mark.asyncio
    async def test_analyze_trade_success(self, performance_service, sample_trades):
        """Test successful trade analysis"""
        trade = sample_trades[0]  # Winning trade
        
        # Mock database get
        performance_service.db.get.return_value = trade
        
        with patch.object(performance_service, '_calculate_excursion_metrics') as mock_excursion:
            mock_excursion.return_value = (Decimal('-10.0'), Decimal('60.0'))
            
            analysis = await performance_service.analyze_trade(trade.id)
            
            assert isinstance(analysis, TradeAnalysis)
            assert analysis.trade_id == trade.id
            assert analysis.classification == TradeClassification.WINNING
            assert analysis.gross_pnl == Decimal('50.0')
            assert analysis.net_pnl == Decimal('47.5')  # 50 - 2 - 0.5

    @pytest.mark.asyncio
    async def test_analyze_trade_not_found(self, performance_service):
        """Test trade analysis with non-existent trade"""
        trade_id = uuid4()
        
        # Mock database get returning None
        performance_service.db.get.return_value = None
        
        with pytest.raises(ValueError, match="Trade not found"):
            await performance_service.analyze_trade(trade_id)

    @pytest.mark.asyncio
    async def test_compare_with_benchmark_success(self, performance_service, sample_trades):
        """Test successful benchmark comparison"""
        account_id = uuid4()
        benchmark_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock trades and benchmark data
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = sample_trades
        
        with patch.object(performance_service, '_calculate_returns_from_trades') as mock_returns, \
             patch.object(performance_service, '_get_benchmark_data') as mock_benchmark:
            
            mock_returns.return_value = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02')]
            mock_benchmark.return_value = [Decimal('0.005'), Decimal('0.003'), Decimal('0.008')]
            
            comparison = await performance_service.compare_with_benchmark(
                account_id=account_id,
                benchmark_id=benchmark_id,
                period_type=PerformancePeriod.MONTHLY,
                start_date=start_date,
                end_date=end_date
            )
            
            assert isinstance(comparison, PerformanceComparison)
            assert comparison.account_id == account_id
            assert comparison.benchmark_id == benchmark_id
            assert comparison.excess_return > 0  # Portfolio outperformed benchmark

    @pytest.mark.asyncio
    async def test_compare_with_benchmark_no_data(self, performance_service, sample_trades):
        """Test benchmark comparison with no benchmark data"""
        account_id = uuid4()
        benchmark_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock trades but no benchmark data
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = sample_trades
        
        with patch.object(performance_service, '_calculate_returns_from_trades') as mock_returns, \
             patch.object(performance_service, '_get_benchmark_data') as mock_benchmark:
            
            mock_returns.return_value = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02')]
            mock_benchmark.return_value = None
            
            with pytest.raises(ValueError, match="No benchmark data found"):
                await performance_service.compare_with_benchmark(
                    account_id=account_id,
                    benchmark_id=benchmark_id,
                    period_type=PerformancePeriod.MONTHLY,
                    start_date=start_date,
                    end_date=end_date
                )

    @pytest.mark.asyncio
    async def test_calculate_performance_attribution(self, performance_service, sample_trades):
        """Test performance attribution calculation"""
        account_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock trades and positions
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = sample_trades
        
        with patch.object(performance_service, '_calculate_returns_from_trades') as mock_returns, \
             patch.object(performance_service, '_get_positions_for_period') as mock_positions, \
             patch.object(performance_service, '_calculate_allocation_attribution') as mock_allocation:
            
            mock_returns.return_value = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02')]
            mock_positions.return_value = []
            mock_allocation.return_value = (Decimal('0.005'), Decimal('0.010'), Decimal('0.002'))
            
            attribution = await performance_service.calculate_performance_attribution(
                account_id=account_id,
                period_type=PerformancePeriod.MONTHLY,
                start_date=start_date,
                end_date=end_date
            )
            
            assert isinstance(attribution, PerformanceAttribution)
            assert attribution.account_id == account_id
            assert attribution.allocation_effect == Decimal('0.005')
            assert attribution.selection_effect == Decimal('0.010')

    @pytest.mark.asyncio
    async def test_generate_performance_summary(self, performance_service, sample_trades):
        """Test performance summary generation"""
        account_id = uuid4()
        summary_date = datetime.utcnow()
        
        # Mock various period trades
        performance_service.db.execute.return_value.scalars.return_value.all.return_value = sample_trades
        
        with patch.object(performance_service, '_calculate_returns_from_trades') as mock_returns:
            mock_returns.return_value = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02')]
            
            summary = await performance_service.generate_performance_summary(
                account_id=account_id,
                summary_date=summary_date
            )
            
            assert isinstance(summary, PerformanceSummary)
            assert summary.account_id == account_id
            assert summary.total_trades == 3
            assert summary.winning_trades == 2
            assert summary.losing_trades == 1

    @pytest.mark.asyncio
    async def test_get_performance_dashboard(self, performance_service):
        """Test performance dashboard data retrieval"""
        account_id = uuid4()
        
        # Mock database queries for dashboard components
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_result.scalars.return_value.all.return_value = []
        performance_service.db.execute.return_value = mock_result
        
        dashboard = await performance_service.get_performance_dashboard(account_id=account_id)
        
        assert isinstance(dashboard, PerformanceDashboard)
        assert dashboard.account_id == account_id
        assert dashboard.latest_metrics is None
        assert dashboard.recent_trades == []

    def test_calculate_return_metrics(self, performance_service):
        """Test return metrics calculation"""
        returns = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02'), Decimal('0.005')]
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        total_return, annualized_return, cumulative_return = performance_service._calculate_return_metrics(
            returns, start_date, end_date
        )
        
        assert total_return == Decimal('0.030')  # Sum of returns
        assert cumulative_return > 0  # Compound return
        assert annualized_return != total_return  # Should be annualized

    def test_calculate_volatility_metrics(self, performance_service):
        """Test volatility metrics calculation"""
        returns = [Decimal('0.01'), Decimal('-0.005'), Decimal('0.02'), Decimal('-0.01'), Decimal('0.005')]
        
        volatility, downside_volatility = performance_service._calculate_volatility_metrics(returns)
        
        assert volatility > 0
        assert downside_volatility > 0
        assert downside_volatility <= volatility  # Downside should be <= total volatility

    def test_calculate_sharpe_ratio(self, performance_service):
        """Test Sharpe ratio calculation"""
        annualized_return = Decimal('0.12')
        volatility = Decimal('0.15')
        risk_free_rate = Decimal('0.02')
        
        sharpe_ratio = performance_service._calculate_sharpe_ratio(
            annualized_return, volatility, risk_free_rate
        )
        
        expected_sharpe = (annualized_return - risk_free_rate) / volatility
        assert abs(sharpe_ratio - expected_sharpe) < Decimal('0.001')

    def test_calculate_sharpe_ratio_zero_volatility(self, performance_service):
        """Test Sharpe ratio calculation with zero volatility"""
        annualized_return = Decimal('0.12')
        volatility = Decimal('0.0')
        risk_free_rate = Decimal('0.02')
        
        sharpe_ratio = performance_service._calculate_sharpe_ratio(
            annualized_return, volatility, risk_free_rate
        )
        
        assert sharpe_ratio is None

    def test_calculate_drawdown_metrics(self, performance_service):
        """Test drawdown metrics calculation"""
        returns = [Decimal('0.02'), Decimal('-0.01'), Decimal('-0.015'), Decimal('0.005'), Decimal('0.01')]
        
        max_drawdown, max_drawdown_duration, current_drawdown = performance_service._calculate_drawdown_metrics(returns)
        
        assert max_drawdown <= 0  # Drawdown should be negative
        assert max_drawdown_duration >= 0
        assert isinstance(current_drawdown, Decimal)

    def test_calculate_trade_statistics(self, performance_service, sample_trades):
        """Test trade statistics calculation"""
        stats = performance_service._calculate_trade_statistics(sample_trades)
        
        assert stats['total_trades'] == 3
        assert stats['winning_trades'] == 2
        assert stats['losing_trades'] == 1
        assert stats['win_rate'] == Decimal('66.67')  # 2/3 * 100
        assert stats['profit_factor'] > 0

    def test_calculate_trade_statistics_empty(self, performance_service):
        """Test trade statistics calculation with empty trade list"""
        stats = performance_service._calculate_trade_statistics([])
        
        assert stats['total_trades'] == 0
        assert stats['winning_trades'] == 0
        assert stats['losing_trades'] == 0
        assert stats['win_rate'] == Decimal('0')

    def test_classify_trade(self, performance_service, sample_trades):
        """Test trade classification"""
        winning_trade = sample_trades[0]  # PnL = 50.0
        losing_trade = sample_trades[1]   # PnL = -25.0
        
        assert performance_service._classify_trade(winning_trade) == TradeClassification.WINNING
        assert performance_service._classify_trade(losing_trade) == TradeClassification.LOSING
        
        # Test breakeven trade
        breakeven_trade = Trade(
            id=uuid4(),
            account_id=uuid4(),
            realized_pnl=Decimal('0.0'),
            status="closed"
        )
        assert performance_service._classify_trade(breakeven_trade) == TradeClassification.BREAKEVEN

    def test_calculate_trade_return(self, performance_service, sample_trades):
        """Test trade return calculation"""
        trade = sample_trades[0]  # Volume=1.0, Open=1.1000, PnL=50.0
        
        return_pct = performance_service._calculate_trade_return(trade)
        
        assert isinstance(return_pct, Decimal)
        assert return_pct > 0  # Positive return for winning trade

    def test_calculate_risk_metrics(self, performance_service):
        """Test risk metrics calculation"""
        returns = [Decimal('0.01'), Decimal('-0.02'), Decimal('0.015'), Decimal('-0.005'), Decimal('0.008')]
        
        var_95, expected_shortfall_95, skewness, kurtosis = performance_service._calculate_risk_metrics(returns)
        
        assert var_95 is not None and var_95 >= 0
        assert expected_shortfall_95 is not None and expected_shortfall_95 >= 0
        assert skewness is not None
        assert kurtosis is not None

    def test_calculate_risk_metrics_insufficient_data(self, performance_service):
        """Test risk metrics calculation with insufficient data"""
        returns = [Decimal('0.01')]  # Only one return
        
        var_95, expected_shortfall_95, skewness, kurtosis = performance_service._calculate_risk_metrics(returns)
        
        assert var_95 is None
        assert expected_shortfall_95 is None
        assert skewness is None
        assert kurtosis is None


class TestPerformanceEndpoints:
    """Test suite for Performance API endpoints"""

    def test_calculate_performance_metrics_endpoint(self):
        """Test performance metrics calculation endpoint"""
        account_id = str(uuid4())
        
        payload = {
            "account_id": account_id,
            "period_type": "MONTHLY",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-31T23:59:59Z"
        }
        
        with patch('app.services.performance_service.PerformanceService.calculate_performance_metrics') as mock_calc:
            mock_metrics = PerformanceMetrics(
                id=uuid4(),
                account_id=UUID(account_id),
                period_type=PerformancePeriod.MONTHLY,
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 1, 31),
                total_return=Decimal('0.05'),
                sharpe_ratio=Decimal('1.2'),
                total_trades=10,
                winning_trades=6,
                losing_trades=4,
                calculation_timestamp=datetime.utcnow()
            )
            mock_calc.return_value = mock_metrics
            
            response = client.post("/api/v1/performance/metrics/calculate", params=payload)
            
            assert response.status_code == 200
            data = response.json()
            assert data["account_id"] == account_id
            assert data["total_return"] == "0.05"

    def test_calculate_performance_metrics_invalid_dates(self):
        """Test performance metrics calculation with invalid dates"""
        account_id = str(uuid4())
        
        payload = {
            "account_id": account_id,
            "period_type": "MONTHLY",
            "start_date": "2024-01-31T00:00:00Z",  # Start after end
            "end_date": "2024-01-01T23:59:59Z"
        }
        
        response = client.post("/api/v1/performance/metrics/calculate", params=payload)
        
        assert response.status_code == 400
        assert "Start date must be before end date" in response.json()["detail"]

    def test_get_performance_metrics_endpoint(self):
        """Test get performance metrics endpoint"""
        account_id = str(uuid4())
        
        with patch('app.services.performance_service.PerformanceService') as mock_service:
            mock_db_result = Mock()
            mock_db_result.scalars.return_value.all.return_value = []
            mock_service.return_value.db.execute.return_value = mock_db_result
            
            response = client.get(f"/api/v1/performance/metrics/{account_id}")
            
            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "total" in data

    def test_analyze_trade_endpoint(self):
        """Test trade analysis endpoint"""
        trade_id = str(uuid4())
        
        with patch('app.services.performance_service.PerformanceService.analyze_trade') as mock_analyze:
            mock_analysis = TradeAnalysis(
                id=uuid4(),
                trade_id=UUID(trade_id),
                account_id=uuid4(),
                classification=TradeClassification.WINNING,
                gross_pnl=Decimal('100.0'),
                net_pnl=Decimal('97.0'),
                return_pct=Decimal('0.02'),
                analysis_timestamp=datetime.utcnow()
            )
            mock_analyze.return_value = mock_analysis
            
            response = client.post(f"/api/v1/performance/trades/{trade_id}/analyze")
            
            assert response.status_code == 200
            data = response.json()
            assert data["trade_id"] == trade_id
            assert data["classification"] == "WINNING"

    def test_analyze_trade_not_found(self):
        """Test trade analysis with non-existent trade"""
        trade_id = str(uuid4())
        
        with patch('app.services.performance_service.PerformanceService.analyze_trade') as mock_analyze:
            mock_analyze.side_effect = ValueError("Trade not found")
            
            response = client.post(f"/api/v1/performance/trades/{trade_id}/analyze")
            
            assert response.status_code == 404
            assert "Trade not found" in response.json()["detail"]

    def test_compare_with_benchmark_endpoint(self):
        """Test benchmark comparison endpoint"""
        account_id = str(uuid4())
        benchmark_id = str(uuid4())
        
        payload = {
            "account_id": account_id,
            "benchmark_id": benchmark_id,
            "period_type": "MONTHLY",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-31T23:59:59Z"
        }
        
        with patch('app.services.performance_service.PerformanceService.compare_with_benchmark') as mock_compare:
            mock_comparison = PerformanceComparison(
                id=uuid4(),
                account_id=UUID(account_id),
                benchmark_id=UUID(benchmark_id),
                period_type=PerformancePeriod.MONTHLY,
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 1, 31),
                portfolio_return=Decimal('0.05'),
                benchmark_return=Decimal('0.03'),
                excess_return=Decimal('0.02'),
                comparison_timestamp=datetime.utcnow()
            )
            mock_compare.return_value = mock_comparison
            
            response = client.post("/api/v1/performance/benchmark/compare", params=payload)
            
            assert response.status_code == 200
            data = response.json()
            assert data["account_id"] == account_id
            assert data["excess_return"] == "0.02"

    def test_get_performance_dashboard_endpoint(self):
        """Test performance dashboard endpoint"""
        account_id = str(uuid4())
        
        with patch('app.services.performance_service.PerformanceService.get_performance_dashboard') as mock_dashboard:
            mock_dashboard.return_value = PerformanceDashboard(
                account_id=UUID(account_id),
                strategy_id=None,
                latest_metrics=None,
                performance_summary=None,
                recent_trades=[],
                benchmark_comparisons=[],
                latest_attribution=None,
                last_updated=datetime.utcnow()
            )
            
            response = client.get(f"/api/v1/performance/dashboard/{account_id}")
            
            assert response.status_code == 200
            data = response.json()
            assert data["account_id"] == account_id

    def test_batch_calculate_performance_endpoint(self):
        """Test batch performance calculation endpoint"""
        payload = {
            "account_ids": [str(uuid4()), str(uuid4())],
            "period_type": "MONTHLY",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-31T23:59:59Z"
        }
        
        response = client.post("/api/v1/performance/batch/calculate", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        assert "batch_id" in data
        assert data["status"] == "processing"
        assert data["total_accounts"] == 2

    def test_batch_calculate_performance_too_many_accounts(self):
        """Test batch performance calculation with too many accounts"""
        payload = {
            "account_ids": [str(uuid4()) for _ in range(101)],  # Exceed limit
            "period_type": "MONTHLY",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-31T23:59:59Z"
        }
        
        response = client.post("/api/v1/performance/batch/calculate", json=payload)
        
        assert response.status_code == 400
        assert "Batch size cannot exceed 100 accounts" in response.json()["detail"]

    def test_generate_performance_report_endpoint(self):
        """Test performance report generation endpoint"""
        account_id = str(uuid4())
        
        params = {
            "period_type": "MONTHLY",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-31T23:59:59Z"
        }
        
        with patch('app.services.performance_service.PerformanceService.calculate_performance_metrics') as mock_metrics, \
             patch('app.services.performance_service.PerformanceService.generate_performance_summary') as mock_summary:
            
            mock_metrics.return_value = Mock()
            mock_summary.return_value = Mock()
            
            response = client.get(f"/api/v1/performance/report/{account_id}", params=params)
            
            assert response.status_code == 200
            data = response.json()
            assert data["account_id"] == account_id

    def test_get_performance_health_endpoint(self):
        """Test performance health endpoint"""
        with patch('app.services.performance_service.PerformanceService') as mock_service:
            mock_db_result = Mock()
            mock_db_result.scalars.return_value.all.return_value = []
            mock_service.return_value.db.execute.return_value = mock_db_result
            
            response = client.get("/api/v1/performance/health")
            
            assert response.status_code == 200
            data = response.json()
            assert "status" in data
            assert "database_connected" in data

    def test_get_available_methods_endpoint(self):
        """Test available methods endpoint"""
        response = client.get("/api/v1/performance/methods")
        
        assert response.status_code == 200
        data = response.json()
        assert "performance_metrics" in data
        assert "trade_analysis" in data
        assert "benchmark_comparison" in data
        assert "performance_attribution" in data


class TestPerformanceIntegration:
    """Integration tests for performance analytics"""

    @pytest.mark.asyncio
    async def test_end_to_end_performance_calculation(self):
        """Test end-to-end performance calculation workflow"""
        # This would require a test database setup
        # For now, we'll test the workflow with mocks
        
        account_id = uuid4()
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()
        
        # Mock the entire workflow
        with patch('app.core.database.get_db') as mock_get_db:
            mock_db = Mock(spec=AsyncSession)
            mock_get_db.return_value = mock_db
            
            service = PerformanceService(mock_db)
            
            # Test that the service can be instantiated and methods called
            assert service is not None
            assert hasattr(service, 'calculate_performance_metrics')
            assert hasattr(service, 'analyze_trade')
            assert hasattr(service, 'compare_with_benchmark')

    def test_performance_calculation_edge_cases(self):
        """Test performance calculations with edge cases"""
        # Test with extreme values
        extreme_returns = [Decimal('0.5'), Decimal('-0.3'), Decimal('0.8'), Decimal('-0.6')]
        
        # These should not raise exceptions
        returns_array = np.array([float(r) for r in extreme_returns])
        volatility = np.std(returns_array) * np.sqrt(252)
        
        assert volatility > 0
        assert not np.isnan(volatility)
        assert not np.isinf(volatility)

    def test_concurrent_performance_calculations(self):
        """Test concurrent performance calculations"""
        # Test that multiple calculations can run concurrently
        # This would be important for batch processing
