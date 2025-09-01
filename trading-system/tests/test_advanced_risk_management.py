"""
Comprehensive test suite for Advanced Risk Management functionality

Tests all advanced risk management features including:
- Value at Risk (VaR) calculations with multiple methodologies
- Correlation analysis and matrix calculations
- Stress testing and scenario analysis
- Portfolio risk metrics and analytics
- Component VaR and risk attribution analysis
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch
import numpy as np

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.testclient import TestClient

from app.models.advanced_risk import (
    VaRCalculation, ComponentVaR, CorrelationMatrix, CorrelationChange,
    StressTest, StressTestResult, RiskScenario, PortfolioRiskMetrics,
    VaRMethod, StressTestType, RiskHorizon
)
from app.models.trading import Position
from app.models.market_data import OHLCVData, TickData
from app.schemas.advanced_risk import (
    VaRCalculationCreate, RiskScenarioCreate, BatchVaRRequest
)
from app.services.advanced_risk_service import AdvancedRiskService


class TestAdvancedRiskService:
    """Test suite for AdvancedRiskService"""

    @pytest.fixture
    async def mock_db(self):
        """Mock database session"""
        db = AsyncMock(spec=AsyncSession)
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        db.refresh = AsyncMock()
        db.get = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.fixture
    def sample_positions(self):
        """Sample portfolio positions for testing"""
        account_id = uuid4()
        return [
            Position(
                id=uuid4(),
                account_id=account_id,
                symbol="EURUSD",
                position_type="long",
                volume=Decimal("100000"),
                open_price=Decimal("1.1000"),
                current_price=Decimal("1.1050"),
                market_value=Decimal("110500"),
                unrealized_pnl=Decimal("500"),
                open_time=datetime.utcnow()
            ),
            Position(
                id=uuid4(),
                account_id=account_id,
                symbol="GBPUSD",
                position_type="long",
                volume=Decimal("50000"),
                open_price=Decimal("1.3000"),
                current_price=Decimal("1.2950"),
                market_value=Decimal("64750"),
                unrealized_pnl=Decimal("-250"),
                open_time=datetime.utcnow()
            ),
            Position(
                id=uuid4(),
                account_id=account_id,
                symbol="USDJPY",
                position_type="short",
                volume=Decimal("75000"),
                open_price=Decimal("110.00"),
                current_price=Decimal("109.50"),
                market_value=Decimal("82125"),
                unrealized_pnl=Decimal("375"),
                open_time=datetime.utcnow()
            )
        ]

    @pytest.fixture
    def sample_price_data(self):
        """Sample historical price data for testing"""
        base_date = datetime.utcnow() - timedelta(days=30)
        symbols = ["EURUSD", "GBPUSD", "USDJPY"]
        price_data = {}
        
        for symbol in symbols:
            prices = []
            base_price = 1.1000 if "EUR" in symbol else (1.3000 if "GBP" in symbol else 110.0)
            
            for i in range(30):
                # Generate realistic price movements
                change = np.random.normal(0, 0.01)  # 1% daily volatility
                price = base_price * (1 + change)
                prices.append(price)
                base_price = price
            
            price_data[symbol] = prices
        
        return price_data

    @pytest.fixture
    def sample_ohlcv_data(self, sample_price_data):
        """Sample OHLCV data for testing"""
        ohlcv_data = []
        base_date = datetime.utcnow() - timedelta(days=30)
        
        for symbol, prices in sample_price_data.items():
            for i, price in enumerate(prices):
                ohlcv = OHLCVData(
                    id=uuid4(),
                    symbol=symbol,
                    timeframe="D1",
                    timestamp=base_date + timedelta(days=i),
                    open=Decimal(str(price * 0.999)),
                    high=Decimal(str(price * 1.002)),
                    low=Decimal(str(price * 0.998)),
                    close=Decimal(str(price)),
                    volume=1000000
                )
                ohlcv_data.append(ohlcv)
        
        return ohlcv_data

    @pytest.mark.asyncio
    async def test_calculate_var_historical(self, mock_db, sample_positions, sample_ohlcv_data):
        """Test Historical VaR calculation"""
        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.return_value = sample_positions
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            sample_positions,  # First call for positions
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "EURUSD"],  # EURUSD prices
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "GBPUSD"],  # GBPUSD prices
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "USDJPY"]   # USDJPY prices
        ]

        service = AdvancedRiskService(mock_db)
        
        # Test VaR calculation
        var_calc = await service.calculate_var(
            account_id=sample_positions[0].account_id,
            method=VaRMethod.HISTORICAL,
            confidence_level=0.95,
            horizon_days=1,
            lookback_days=30
        )

        # Assertions
        assert isinstance(var_calc, VaRCalculation)
        assert var_calc.method == VaRMethod.HISTORICAL
        assert var_calc.confidence_level == Decimal("0.95")
        assert var_calc.horizon_days == 1
        assert var_calc.lookback_days == 30
        assert var_calc.var_value > 0
        assert var_calc.expected_shortfall is not None
        assert var_calc.portfolio_value > 0
        assert var_calc.validation_metrics is not None

        # Verify database operations
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_calculate_var_monte_carlo(self, mock_db, sample_positions, sample_ohlcv_data):
        """Test Monte Carlo VaR calculation"""
        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            sample_positions,  # First call for positions
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "EURUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "GBPUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "USDJPY"]
        ]

        service = AdvancedRiskService(mock_db)
        
        # Test Monte Carlo VaR calculation
        var_calc = await service.calculate_var(
            account_id=sample_positions[0].account_id,
            method=VaRMethod.MONTE_CARLO,
            confidence_level=0.99,
            horizon_days=5,
            lookback_days=252
        )

        # Assertions
        assert var_calc.method == VaRMethod.MONTE_CARLO
        assert var_calc.confidence_level == Decimal("0.99")
        assert var_calc.horizon_days == 5
        assert var_calc.var_value > 0
        assert var_calc.expected_shortfall > 0

    @pytest.mark.asyncio
    async def test_calculate_component_var(self, mock_db, sample_positions, sample_ohlcv_data):
        """Test Component VaR calculation"""
        # Create sample VaR calculation
        var_calc = VaRCalculation(
            id=uuid4(),
            account_id=sample_positions[0].account_id,
            method=VaRMethod.HISTORICAL,
            confidence_level=Decimal("0.95"),
            horizon_days=1,
            lookback_days=252,
            var_value=Decimal("5000.00"),
            expected_shortfall=Decimal("7500.00"),
            portfolio_value=sum(pos.market_value for pos in sample_positions),
            validation_metrics={},
            calculation_timestamp=datetime.utcnow()
        )

        # Setup mocks
        mock_db.get.return_value = var_calc
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            sample_positions,  # Positions
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "EURUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "GBPUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "USDJPY"]
        ]

        service = AdvancedRiskService(mock_db)
        
        # Test Component VaR calculation
        component_vars = await service.calculate_component_var(var_calc.id)

        # Assertions
        assert len(component_vars) == len(sample_positions)
        
        for cv in component_vars:
            assert isinstance(cv, ComponentVaR)
            assert cv.var_calculation_id == var_calc.id
            assert cv.symbol in [pos.symbol for pos in sample_positions]
            assert cv.position_value > 0
            assert cv.weight > 0
            assert cv.marginal_var is not None
            assert cv.component_var is not None
            assert cv.risk_contribution_pct is not None

        # Verify total risk contribution sums to 100%
        total_contribution = sum(float(cv.risk_contribution_pct) for cv in component_vars)
        assert abs(total_contribution - 100.0) < 1.0  # Allow small rounding errors

    @pytest.mark.asyncio
    async def test_calculate_correlation_matrix(self, mock_db, sample_ohlcv_data):
        """Test correlation matrix calculation with PCA"""
        symbols = ["EURUSD", "GBPUSD", "USDJPY"]
        
        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == symbol]
            for symbol in symbols
        ]

        service = AdvancedRiskService(mock_db)
        
        # Test correlation matrix calculation
        corr_matrix = await service.calculate_correlation_matrix(
            symbols=symbols,
            lookback_days=30
        )

        # Assertions
        assert isinstance(corr_matrix, CorrelationMatrix)
        assert corr_matrix.symbols == symbols
        assert len(corr_matrix.correlation_matrix) == len(symbols)
        assert len(corr_matrix.correlation_matrix[0]) == len(symbols)
        assert len(corr_matrix.eigenvalues) == len(symbols)
        assert len(corr_matrix.explained_variance) == len(symbols)
        assert corr_matrix.components_95_pct > 0
        assert corr_matrix.lookback_days == 30

        # Verify correlation matrix properties
        correlation_matrix = np.array(corr_matrix.correlation_matrix)
        
        # Diagonal elements should be 1
        for i in range(len(symbols)):
            assert abs(correlation_matrix[i][i] - 1.0) < 1e-10
        
        # Matrix should be symmetric
        assert np.allclose(correlation_matrix, correlation_matrix.T)

    @pytest.mark.asyncio
    async def test_run_stress_test(self, mock_db, sample_positions):
        """Test stress testing functionality"""
        # Create sample risk scenario
        scenario = RiskScenario(
            id=uuid4(),
            name="Market Crash Scenario",
            description="Severe market downturn",
            scenario_type="market_stress",
            asset_shocks={
                "EURUSD": -0.05,  # 5% decline
                "GBPUSD": -0.08,  # 8% decline
                "USDJPY": 0.03    # 3% increase (USD strength)
            },
            created_timestamp=datetime.utcnow()
        )

        # Setup mocks
        mock_db.get.return_value = scenario
        mock_db.execute.return_value.scalars.return_value.all.return_value = sample_positions

        service = AdvancedRiskService(mock_db)
        
        # Test stress test
        stress_test = await service.run_stress_test(
            account_id=sample_positions[0].account_id,
            scenario_id=scenario.id,
            test_type=StressTestType.SCENARIO
        )

        # Assertions
        assert isinstance(stress_test, StressTest)
        assert stress_test.account_id == sample_positions[0].account_id
        assert stress_test.scenario_id == scenario.id
        assert stress_test.test_type == StressTestType.SCENARIO
        assert stress_test.current_portfolio_value > 0
        assert stress_test.stressed_portfolio_value > 0
        assert stress_test.total_pnl_impact != 0  # Should have some impact
        assert stress_test.pnl_impact_pct != 0
        assert len(stress_test.results) == len(sample_positions)

        # Verify individual position results
        for result in stress_test.results:
            assert isinstance(result, StressTestResult)
            assert result.symbol in [pos.symbol for pos in sample_positions]
            assert result.current_value > 0
            assert result.stressed_value > 0
            assert result.shock_applied in scenario.asset_shocks.values()

    @pytest.mark.asyncio
    async def test_calculate_portfolio_risk_metrics(self, mock_db, sample_positions, sample_ohlcv_data):
        """Test comprehensive portfolio risk metrics calculation"""
        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            sample_positions,  # Positions
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "EURUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "GBPUSD"],
            [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "USDJPY"]
        ]

        service = AdvancedRiskService(mock_db)
        
        # Test portfolio risk metrics calculation
        risk_metrics = await service.calculate_portfolio_risk_metrics(
            account_id=sample_positions[0].account_id,
            horizon=RiskHorizon.DAILY
        )

        # Assertions
        assert isinstance(risk_metrics, PortfolioRiskMetrics)
        assert risk_metrics.account_id == sample_positions[0].account_id
        assert risk_metrics.total_portfolio_value > 0
        assert risk_metrics.num_positions == len(sample_positions)
        assert 0 < risk_metrics.max_position_weight <= 1
        assert 0 < risk_metrics.concentration_hhi <= 1
        assert risk_metrics.effective_positions > 0
        assert 0 <= risk_metrics.diversification_ratio <= 1
        assert risk_metrics.portfolio_volatility > 0
        assert risk_metrics.var_95 is not None
        assert risk_metrics.var_99 is not None
        assert risk_metrics.expected_shortfall_95 is not None
        assert risk_metrics.expected_shortfall_99 is not None
        assert risk_metrics.max_drawdown <= 0  # Drawdown should be negative
        assert risk_metrics.horizon == RiskHorizon.DAILY

    @pytest.mark.asyncio
    async def test_get_risk_dashboard(self, mock_db, sample_positions):
        """Test risk dashboard data aggregation"""
        account_id = sample_positions[0].account_id
        
        # Create sample data
        var_calculations = [
            VaRCalculation(
                id=uuid4(),
                account_id=account_id,
                method=VaRMethod.HISTORICAL,
                confidence_level=Decimal("0.95"),
                horizon_days=1,
                lookback_days=252,
                var_value=Decimal("5000.00"),
                expected_shortfall=Decimal("7500.00"),
                portfolio_value=Decimal("250000.00"),
                validation_metrics={},
                calculation_timestamp=datetime.utcnow()
            )
        ]
        
        portfolio_metrics = PortfolioRiskMetrics(
            id=uuid4(),
            account_id=account_id,
            total_portfolio_value=Decimal("250000.00"),
            num_positions=3,
            max_position_weight=Decimal("0.45"),
            concentration_hhi=Decimal("0.35"),
            effective_positions=Decimal("2.85"),
            diversification_ratio=Decimal("0.95"),
            portfolio_volatility=Decimal("0.15"),
            var_95=Decimal("-0.025"),
            var_99=Decimal("-0.045"),
            expected_shortfall_95=Decimal("-0.035"),
            expected_shortfall_99=Decimal("-0.065"),
            max_drawdown=Decimal("-0.08"),
            skewness=Decimal("-0.2"),
            kurtosis=Decimal("3.5"),
            horizon=RiskHorizon.DAILY,
            calculation_timestamp=datetime.utcnow()
        )

        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.side_effect = [
            var_calculations,  # VaR calculations
            [],  # Stress tests
            []   # Correlation matrices
        ]
        mock_db.execute.return_value.scalar_one_or_none.return_value = portfolio_metrics

        service = AdvancedRiskService(mock_db)
        
        # Test risk dashboard
        dashboard = await service.get_risk_dashboard(account_id)

        # Assertions
        assert dashboard.var_calculations == var_calculations
        assert dashboard.portfolio_metrics == portfolio_metrics
        assert dashboard.stress_tests == []
        assert dashboard.correlation_matrices == []
        assert dashboard.last_updated is not None

    @pytest.mark.asyncio
    async def test_batch_calculate_var(self, mock_db, sample_positions):
        """Test batch VaR calculation processing"""
        account_ids = [uuid4(), uuid4()]
        methods = [VaRMethod.HISTORICAL, VaRMethod.PARAMETRIC]
        
        # Setup mocks
        mock_db.execute.return_value.scalars.return_value.all.return_value = sample_positions

        service = AdvancedRiskService(mock_db)
        
        # Create batch request
        batch_request = BatchVaRRequest(
            account_ids=account_ids,
            methods=methods,
            confidence_level=0.95,
            horizon_days=1,
            lookback_days=252
        )

        # Test batch processing
        with patch.object(service, 'calculate_var') as mock_calculate_var:
            mock_var_calc = VaRCalculation(
                id=uuid4(),
                account_id=account_ids[0],
                method=VaRMethod.HISTORICAL,
                confidence_level=Decimal("0.95"),
                horizon_days=1,
                lookback_days=252,
                var_value=Decimal("5000.00"),
                expected_shortfall=Decimal("7500.00"),
                portfolio_value=Decimal("250000.00"),
                validation_metrics={},
                calculation_timestamp=datetime.utcnow()
            )
            mock_calculate_var.return_value = mock_var_calc
            
            batch_status = await service.batch_calculate_var(batch_request)

            # Assertions
            assert batch_status.total_items == len(account_ids) * len(methods)
            assert batch_status.completed_items == batch_status.total_items
            assert batch_status.failed_items == 0
            assert batch_status.success_rate == 100.0
            assert len(batch_status.results) == batch_status.total_items
            assert batch_status.status == "completed"

            # Verify calculate_var was called for each combination
            assert mock_calculate_var.call_count == len(account_ids) * len(methods)

    @pytest.mark.asyncio
    async def test_detect_correlation_changes(self, mock_db, sample_ohlcv_data):
        """Test correlation change detection"""
        symbols = ["EURUSD", "GBPUSD"]
        
        # Create mock correlation matrix
        mock_corr_matrix = CorrelationMatrix(
            id=uuid4(),
            account_id=None,
            symbols=symbols,
            correlation_matrix=[[1.0, 0.7], [0.7, 1.0]],
            eigenvalues=[1.7, 0.3],
            eigenvectors=[[0.707, 0.707], [-0.707, 0.707]],
            explained_variance=[0.85, 0.15],
            components_95_pct=1,
            lookback_days=252,
            calculation_timestamp=datetime.utcnow()
        )

        # Setup mocks
        with patch.object(AdvancedRiskService, 'calculate_correlation_matrix') as mock_calc_corr:
            mock_calc_corr.return_value = mock_corr_matrix
            
            # Mock historical price data (different correlation)
            mock_db.execute.return_value.scalars.return_value.all.side_effect = [
                [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "EURUSD"],
                [ohlcv for ohlcv in sample_ohlcv_data if ohlcv.symbol == "GBPUSD"]
            ]

            service = AdvancedRiskService(mock_db)
            
            # Test correlation change detection
            correlation_changes = await service.detect_correlation_changes(
                symbols=symbols,
                lookback_days=252,
                threshold=0.2
            )

            # Assertions - should detect changes if historical correlation differs significantly
            assert isinstance(correlation_changes, list)
            # Note: Actual changes depend on the mock data correlation vs current correlation

    def test_validation_metrics_calculation(self):
        """Test VaR validation metrics calculation"""
        service = AdvancedRiskService(AsyncMock())
        
        # Sample returns and VaR value
        returns = [-0.02, -0.01, 0.01, 0.02, -0.03, 0.015, -0.005, 0.025, -0.015, 0.01]
        var_value = 0.02  # 2% VaR
        confidence_level = 0.95
        
        # Test validation metrics
        metrics = service._calculate_validation_metrics(returns, var_value, confidence_level)
        
        # Assertions
        assert "violations" in metrics
        assert "total_observations" in metrics
        assert "violation_rate" in metrics
        assert "expected_violation_rate" in metrics
        assert "kupiec_lr_statistic" in metrics
        assert "kupiec_p_value" in metrics
        
        assert metrics["total_observations"] == len(returns)
        assert metrics["expected_violation_rate"] == 1 - confidence_level
        assert 0 <= metrics["violation_rate"] <= 1
        assert 0 <= metrics["kupiec_p_value"] <= 1

    def test_returns_calculation(self):
        """Test returns calculation from price data"""
        service = AdvancedRiskService(AsyncMock())
        
        # Sample price data
        price_data = {
            "EURUSD": [1.1000, 1.1050, 1.1025, 1.1075, 1.1100],
            "GBPUSD": [1.3000, 1.2950, 1.2975, 1.2925, 1.2950]
        }
        
        # Test returns calculation
        returns_data = service._calculate_returns(price_data)
        
        # Assertions
        assert "EURUSD" in returns_data
        assert "GBPUSD" in returns_data
        assert len(returns_data["EURUSD"]) == len(price_data["EURUSD"]) - 1
        assert len(returns_data["GBPUSD"]) == len(price_data["GBPUSD"]) - 1
        
        # Verify first return calculation
        expected_eur_return = (1.1050 - 1.1000) / 1.1000
        assert abs(returns_data["EURUSD"][0] - expected_eur_return) < 1e-10


class TestAdvancedRiskAPI:
    """Test suite for Advanced Risk Management API endpoints"""

    @pytest.fixture
    def client(self):
        """Test client for API endpoints"""
        from app.main import app
        return TestClient(app)

    def test_health_check_endpoint(self, client):
        """Test advanced risk health check endpoint"""
        response = client.get("/api/v1/advanced-risk/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "advanced_risk_management"
        assert "features" in data
        assert "var_calculation" in data["features"]

    def test_get_available_methods_endpoint(self, client):
        """Test available methods endpoint"""
        response = client.get("/api/v1/advanced-risk/methods")
        
        assert response.status_code == 200
        data = response.json()
        assert "var_methods" in data
        assert "stress_test_types" in data
        assert "risk_horizons" in data
        assert "confidence_levels" in data
        assert "supported_features" in data
        
        # Verify VaR methods are included
        assert "historical" in data["var_methods"]
        assert "monte_carlo" in data["var_methods"]
        assert "parametric" in data["var_methods"]
        assert "cornish_fisher" in data["var_methods"]

    @pytest.mark.asyncio
    async def test_calculate_var_endpoint_validation(self, client):
        """Test VaR calculation endpoint input validation"""
        # Test missing required parameters
        response = client.post("/api/v1/advanced-risk/var/calculate")
        assert response.status_code == 422  # Validation error
        
        # Test invalid confidence level
        response = client.post(
            "/api/v1/advanced-risk/var/calculate",
            params={
                "account_id": str(uuid4()),
                "method": "historical",
                "confidence_level": 1.5  # Invalid - should be <= 0.99
            }
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_correlation_matrix_endpoint_validation(self, client):
        """Test correlation matrix endpoint validation"""
        # Test insufficient symbols
        response = client.post(
            "/api/v1/advanced-risk/correlation/calculate",
            json=["EURUSD"]  # Only one symbol - should require at least 2
        )
        assert response.status_code == 400
        assert "At least 2 symbols required" in response.json()["detail"]


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
