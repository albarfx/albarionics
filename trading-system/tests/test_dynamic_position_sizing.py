"""
Comprehensive tests for Dynamic Position Sizing functionality.
Tests all sizing methodologies, market condition assessments, and alert generation.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dynamic_position_sizing import (
    MarketCondition, PositionSizingRule, DynamicPositionSize,
    VolatilityModel, LiquidityModel, PositionSizingAlert,
    PositionSizingPerformance, SizingMethodology, VolatilityRegime,
    LiquidityRegime, AlertType, AlertSeverity
)
from app.services.dynamic_position_sizing_service import DynamicPositionSizingService
from app.core.exceptions import ValidationError


class TestDynamicPositionSizingService:
    """Test suite for Dynamic Position Sizing Service."""

    @pytest.fixture
    async def service(self, db_session: AsyncSession):
        """Create service instance with mocked dependencies."""
        return DynamicPositionSizingService(db_session)

    @pytest.fixture
    def sample_market_condition(self):
        """Create sample market condition for testing."""
        return MarketCondition(
            id=1,
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            volatility_regime=VolatilityRegime.NORMAL,
            liquidity_regime=LiquidityRegime.NORMAL,
            volatility_percentile=Decimal("50.0"),
            liquidity_score=Decimal("75.0"),
            correlation_adjustment=Decimal("1.0"),
            session_adjustment=Decimal("1.0"),
            risk_adjustment=Decimal("1.0"),
            confidence_score=Decimal("85.0")
        )

    @pytest.fixture
    def sample_sizing_rule(self):
        """Create sample position sizing rule for testing."""
        return PositionSizingRule(
            id=1,
            name="Conservative Strategy",
            methodology=SizingMethodology.VOLATILITY_ADJUSTED,
            base_size_percent=Decimal("2.0"),
            max_size_percent=Decimal("5.0"),
            volatility_lookback_days=20,
            risk_free_rate=Decimal("2.5"),
            confidence_level=Decimal("95.0"),
            kelly_fraction=Decimal("0.25"),
            atr_multiplier=Decimal("2.0"),
            is_active=True
        )

    @pytest.mark.asyncio
    async def test_calculate_position_size_fixed_percent(self, service, sample_market_condition, sample_sizing_rule):
        """Test fixed percent position sizing methodology."""
        sample_sizing_rule.methodology = SizingMethodology.FIXED_PERCENT
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                result = await service.calculate_position_size(
                    symbol="EURUSD",
                    account_balance=Decimal("100000"),
                    current_price=Decimal("1.1000"),
                    strategy_id=1
                )
                
                assert result.methodology == SizingMethodology.FIXED_PERCENT
                assert result.base_position_size == Decimal("2000.00")  # 2% of 100k
                assert result.adjusted_position_size > 0
                assert result.confidence_score > 0

    @pytest.mark.asyncio
    async def test_calculate_position_size_volatility_adjusted(self, service, sample_market_condition, sample_sizing_rule):
        """Test volatility-adjusted position sizing methodology."""
        sample_sizing_rule.methodology = SizingMethodology.VOLATILITY_ADJUSTED
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service, '_calculate_volatility_metrics', return_value={
                    'current_volatility': Decimal("0.015"),
                    'average_volatility': Decimal("0.012"),
                    'volatility_ratio': Decimal("1.25")
                }):
                    result = await service.calculate_position_size(
                        symbol="EURUSD",
                        account_balance=Decimal("100000"),
                        current_price=Decimal("1.1000"),
                        strategy_id=1
                    )
                    
                    assert result.methodology == SizingMethodology.VOLATILITY_ADJUSTED
                    assert result.volatility_adjustment != Decimal("1.0")
                    assert result.adjusted_position_size != result.base_position_size

    @pytest.mark.asyncio
    async def test_calculate_position_size_atr_based(self, service, sample_market_condition, sample_sizing_rule):
        """Test ATR-based position sizing methodology."""
        sample_sizing_rule.methodology = SizingMethodology.ATR_BASED
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service, '_calculate_atr', return_value=Decimal("0.0050")):
                    result = await service.calculate_position_size(
                        symbol="EURUSD",
                        account_balance=Decimal("100000"),
                        current_price=Decimal("1.1000"),
                        strategy_id=1,
                        stop_loss_distance=Decimal("0.0100")
                    )
                    
                    assert result.methodology == SizingMethodology.ATR_BASED
                    assert result.atr_value == Decimal("0.0050")
                    assert result.adjusted_position_size > 0

    @pytest.mark.asyncio
    async def test_calculate_position_size_kelly_criterion(self, service, sample_market_condition, sample_sizing_rule):
        """Test Kelly Criterion position sizing methodology."""
        sample_sizing_rule.methodology = SizingMethodology.KELLY_CRITERION
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service, '_calculate_kelly_fraction', return_value=Decimal("0.15")):
                    result = await service.calculate_position_size(
                        symbol="EURUSD",
                        account_balance=Decimal("100000"),
                        current_price=Decimal("1.1000"),
                        strategy_id=1,
                        win_rate=Decimal("0.60"),
                        avg_win=Decimal("150.0"),
                        avg_loss=Decimal("100.0")
                    )
                    
                    assert result.methodology == SizingMethodology.KELLY_CRITERION
                    assert result.kelly_fraction == Decimal("0.15")
                    assert result.adjusted_position_size > 0

    @pytest.mark.asyncio
    async def test_calculate_position_size_var_based(self, service, sample_market_condition, sample_sizing_rule):
        """Test VaR-based position sizing methodology."""
        sample_sizing_rule.methodology = SizingMethodology.VAR_BASED
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service, '_calculate_var_limit', return_value=Decimal("1000.0")):
                    result = await service.calculate_position_size(
                        symbol="EURUSD",
                        account_balance=Decimal("100000"),
                        current_price=Decimal("1.1000"),
                        strategy_id=1
                    )
                    
                    assert result.methodology == SizingMethodology.VAR_BASED
                    assert result.var_limit == Decimal("1000.0")
                    assert result.adjusted_position_size > 0

    @pytest.mark.asyncio
    async def test_market_condition_assessment_high_volatility(self, service):
        """Test market condition assessment for high volatility regime."""
        with patch.object(service, '_calculate_volatility_metrics', return_value={
            'current_volatility': Decimal("0.025"),
            'average_volatility': Decimal("0.012"),
            'volatility_ratio': Decimal("2.08")
        }):
            with patch.object(service, '_calculate_liquidity_metrics', return_value={
                'bid_ask_spread': Decimal("0.0002"),
                'market_depth': Decimal("1000000"),
                'liquidity_score': Decimal("60.0")
            }):
                condition = await service._assess_market_conditions("EURUSD")
                
                assert condition.volatility_regime == VolatilityRegime.HIGH
                assert condition.volatility_percentile > Decimal("80.0")
                assert condition.confidence_score > 0

    @pytest.mark.asyncio
    async def test_market_condition_assessment_low_liquidity(self, service):
        """Test market condition assessment for low liquidity regime."""
        with patch.object(service, '_calculate_volatility_metrics', return_value={
            'current_volatility': Decimal("0.008"),
            'average_volatility': Decimal("0.012"),
            'volatility_ratio': Decimal("0.67")
        }):
            with patch.object(service, '_calculate_liquidity_metrics', return_value={
                'bid_ask_spread': Decimal("0.0008"),
                'market_depth': Decimal("100000"),
                'liquidity_score': Decimal("25.0")
            }):
                condition = await service._assess_market_conditions("EURUSD")
                
                assert condition.liquidity_regime == LiquidityRegime.LOW
                assert condition.liquidity_score < Decimal("40.0")
                assert condition.risk_adjustment < Decimal("1.0")

    @pytest.mark.asyncio
    async def test_adjustment_factors_calculation(self, service, sample_market_condition):
        """Test calculation of various adjustment factors."""
        adjustments = await service._calculate_adjustment_factors(sample_market_condition, "EURUSD")
        
        assert 'volatility_adjustment' in adjustments
        assert 'liquidity_adjustment' in adjustments
        assert 'correlation_adjustment' in adjustments
        assert 'session_adjustment' in adjustments
        assert 'risk_adjustment' in adjustments
        
        # All adjustments should be positive
        for key, value in adjustments.items():
            assert value > 0
            assert isinstance(value, Decimal)

    @pytest.mark.asyncio
    async def test_position_size_limits_enforcement(self, service, sample_market_condition, sample_sizing_rule):
        """Test that position size limits are properly enforced."""
        # Set a very high base size to test max limit
        sample_sizing_rule.base_size_percent = Decimal("10.0")
        sample_sizing_rule.max_size_percent = Decimal("3.0")
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                result = await service.calculate_position_size(
                    symbol="EURUSD",
                    account_balance=Decimal("100000"),
                    current_price=Decimal("1.1000"),
                    strategy_id=1
                )
                
                # Should be capped at max_size_percent
                max_allowed = Decimal("100000") * sample_sizing_rule.max_size_percent / 100
                assert result.adjusted_position_size <= max_allowed

    @pytest.mark.asyncio
    async def test_alert_generation_oversized_position(self, service, sample_market_condition, sample_sizing_rule):
        """Test alert generation for oversized positions."""
        # Create a scenario that should trigger an oversized position alert
        sample_sizing_rule.max_size_percent = Decimal("1.0")  # Very low limit
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service.db.add) as mock_add:
                    with patch.object(service.db.commit) as mock_commit:
                        result = await service.calculate_position_size(
                            symbol="EURUSD",
                            account_balance=Decimal("100000"),
                            current_price=Decimal("1.1000"),
                            strategy_id=1
                        )
                        
                        # Check if alert was created
                        mock_add.assert_called()
                        alert_calls = [call for call in mock_add.call_args_list 
                                     if isinstance(call[0][0], PositionSizingAlert)]
                        assert len(alert_calls) > 0

    @pytest.mark.asyncio
    async def test_alert_generation_high_risk_scenario(self, service, sample_market_condition, sample_sizing_rule):
        """Test alert generation for high-risk scenarios."""
        # Create high-risk market conditions
        sample_market_condition.volatility_regime = VolatilityRegime.EXTREME
        sample_market_condition.liquidity_regime = LiquidityRegime.LOW
        sample_market_condition.confidence_score = Decimal("30.0")  # Low confidence
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service.db.add) as mock_add:
                    with patch.object(service.db.commit) as mock_commit:
                        result = await service.calculate_position_size(
                            symbol="EURUSD",
                            account_balance=Decimal("100000"),
                            current_price=Decimal("1.1000"),
                            strategy_id=1
                        )
                        
                        # Should generate high-risk alert
                        mock_add.assert_called()
                        alert_calls = [call for call in mock_add.call_args_list 
                                     if isinstance(call[0][0], PositionSizingAlert)]
                        assert len(alert_calls) > 0

    @pytest.mark.asyncio
    async def test_alert_generation_low_confidence(self, service, sample_market_condition, sample_sizing_rule):
        """Test alert generation for low confidence calculations."""
        sample_market_condition.confidence_score = Decimal("25.0")  # Very low confidence
        
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service.db.add) as mock_add:
                    with patch.object(service.db.commit) as mock_commit:
                        result = await service.calculate_position_size(
                            symbol="EURUSD",
                            account_balance=Decimal("100000"),
                            current_price=Decimal("1.1000"),
                            strategy_id=1
                        )
                        
                        # Should generate low confidence alert
                        mock_add.assert_called()
                        alert_calls = [call for call in mock_add.call_args_list 
                                     if isinstance(call[0][0], PositionSizingAlert)]
                        assert len(alert_calls) > 0

    @pytest.mark.asyncio
    async def test_performance_tracking(self, service, sample_market_condition, sample_sizing_rule):
        """Test performance tracking for position sizing decisions."""
        with patch.object(service, '_get_or_create_market_condition', return_value=sample_market_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sample_sizing_rule):
                with patch.object(service.db.add) as mock_add:
                    with patch.object(service.db.commit) as mock_commit:
                        result = await service.calculate_position_size(
                            symbol="EURUSD",
                            account_balance=Decimal("100000"),
                            current_price=Decimal("1.1000"),
                            strategy_id=1
                        )
                        
                        # Check if performance record was created
                        mock_add.assert_called()
                        perf_calls = [call for call in mock_add.call_args_list 
                                    if isinstance(call[0][0], PositionSizingPerformance)]
                        assert len(perf_calls) > 0

    @pytest.mark.asyncio
    async def test_error_handling_invalid_parameters(self, service):
        """Test error handling for invalid parameters."""
        with pytest.raises(ValidationError):
            await service.calculate_position_size(
                symbol="",  # Invalid symbol
                account_balance=Decimal("100000"),
                current_price=Decimal("1.1000"),
                strategy_id=1
            )
        
        with pytest.raises(ValidationError):
            await service.calculate_position_size(
                symbol="EURUSD",
                account_balance=Decimal("0"),  # Invalid balance
                current_price=Decimal("1.1000"),
                strategy_id=1
            )
        
        with pytest.raises(ValidationError):
            await service.calculate_position_size(
                symbol="EURUSD",
                account_balance=Decimal("100000"),
                current_price=Decimal("0"),  # Invalid price
                strategy_id=1
            )

    @pytest.mark.asyncio
    async def test_default_rule_creation(self, service):
        """Test creation of default sizing rule when none exists."""
        with patch.object(service, '_get_active_sizing_rule', return_value=None):
            with patch.object(service.db.add) as mock_add:
                with patch.object(service.db.commit) as mock_commit:
                    with patch.object(service.db.refresh) as mock_refresh:
                        # Mock the created default rule
                        default_rule = PositionSizingRule(
                            id=1,
                            name="Default Conservative",
                            methodology=SizingMethodology.FIXED_PERCENT,
                            base_size_percent=Decimal("1.0"),
                            max_size_percent=Decimal("2.0"),
                            is_active=True
                        )
                        mock_refresh.side_effect = lambda obj: setattr(obj, 'id', 1)
                        
                        with patch.object(service, '_get_or_create_market_condition') as mock_condition:
                            mock_condition.return_value = MarketCondition(
                                id=1,
                                symbol="EURUSD",
                                timestamp=datetime.utcnow(),
                                volatility_regime=VolatilityRegime.NORMAL,
                                liquidity_regime=LiquidityRegime.NORMAL,
                                confidence_score=Decimal("80.0")
                            )
                            
                            result = await service.calculate_position_size(
                                symbol="EURUSD",
                                account_balance=Decimal("100000"),
                                current_price=Decimal("1.1000"),
                                strategy_id=1
                            )
                            
                            # Should create default rule
                            mock_add.assert_called()
                            rule_calls = [call for call in mock_add.call_args_list 
                                        if isinstance(call[0][0], PositionSizingRule)]
                            assert len(rule_calls) > 0

    @pytest.mark.asyncio
    async def test_volatility_metrics_calculation(self, service):
        """Test volatility metrics calculation helper method."""
        # Mock historical price data
        mock_prices = [
            Decimal("1.1000"), Decimal("1.1050"), Decimal("1.1020"),
            Decimal("1.1080"), Decimal("1.1040"), Decimal("1.1100"),
            Decimal("1.1070"), Decimal("1.1090"), Decimal("1.1060"),
            Decimal("1.1110"), Decimal("1.1080"), Decimal("1.1120")
        ]
        
        with patch.object(service, '_get_historical_prices', return_value=mock_prices):
            metrics = await service._calculate_volatility_metrics("EURUSD", 20)
            
            assert 'current_volatility' in metrics
            assert 'average_volatility' in metrics
            assert 'volatility_ratio' in metrics
            assert all(isinstance(v, Decimal) for v in metrics.values())
            assert all(v > 0 for v in metrics.values())

    @pytest.mark.asyncio
    async def test_liquidity_metrics_calculation(self, service):
        """Test liquidity metrics calculation helper method."""
        with patch.object(service, '_get_market_depth_data', return_value={
            'bid_ask_spread': Decimal("0.0002"),
            'market_depth': Decimal("5000000"),
            'volume_profile': Decimal("1000000")
        }):
            metrics = await service._calculate_liquidity_metrics("EURUSD")
            
            assert 'bid_ask_spread' in metrics
            assert 'market_depth' in metrics
            assert 'liquidity_score' in metrics
            assert all(isinstance(v, Decimal) for v in metrics.values())
            assert metrics['liquidity_score'] > 0

    @pytest.mark.asyncio
    async def test_correlation_adjustment_calculation(self, service):
        """Test correlation adjustment calculation."""
        with patch.object(service, '_get_portfolio_correlations', return_value={
            'GBPUSD': Decimal("0.85"),
            'AUDUSD': Decimal("0.65"),
            'USDJPY': Decimal("-0.45")
        }):
            adjustment = await service._calculate_correlation_adjustment("EURUSD")
            
            assert isinstance(adjustment, Decimal)
            assert adjustment > 0
            assert adjustment <= Decimal("1.0")  # Should reduce size due to correlations

    @pytest.mark.asyncio
    async def test_session_adjustment_calculation(self, service):
        """Test trading session adjustment calculation."""
        # Test during London session (high liquidity)
        london_time = datetime.utcnow().replace(hour=10, minute=0)
        with patch('app.services.dynamic_position_sizing_service.datetime') as mock_dt:
            mock_dt.utcnow.return_value = london_time
            
            adjustment = await service._calculate_session_adjustment("EURUSD")
            
            assert isinstance(adjustment, Decimal)
            assert adjustment > 0
            # Should be close to 1.0 during major session

    @pytest.mark.asyncio
    async def test_risk_adjustment_calculation(self, service, sample_market_condition):
        """Test risk adjustment calculation based on market conditions."""
        # High volatility, low liquidity scenario
        sample_market_condition.volatility_regime = VolatilityRegime.HIGH
        sample_market_condition.liquidity_regime = LiquidityRegime.LOW
        
        adjustment = await service._calculate_risk_adjustment(sample_market_condition)
        
        assert isinstance(adjustment, Decimal)
        assert adjustment > 0
        assert adjustment < Decimal("1.0")  # Should reduce size in high-risk conditions

    @pytest.mark.asyncio
    async def test_kelly_fraction_calculation(self, service):
        """Test Kelly Criterion fraction calculation."""
        kelly_fraction = await service._calculate_kelly_fraction(
            win_rate=Decimal("0.60"),
            avg_win=Decimal("150.0"),
            avg_loss=Decimal("100.0")
        )
        
        assert isinstance(kelly_fraction, Decimal)
        assert kelly_fraction > 0
        assert kelly_fraction < Decimal("1.0")
        # Kelly = (bp - q) / b where b = avg_win/avg_loss, p = win_rate, q = 1-p
        expected = (Decimal("0.60") * Decimal("1.5") - Decimal("0.40")) / Decimal("1.5")
        assert abs(kelly_fraction - expected) < Decimal("0.01")

    @pytest.mark.asyncio
    async def test_var_limit_calculation(self, service):
        """Test VaR limit calculation."""
        with patch.object(service, '_calculate_portfolio_var', return_value=Decimal("2500.0")):
            var_limit = await service._calculate_var_limit(
                account_balance=Decimal("100000"),
                confidence_level=Decimal("95.0"),
                symbol="EURUSD"
            )
            
            assert isinstance(var_limit, Decimal)
            assert var_limit > 0
            assert var_limit < Decimal("100000")  # Should be less than account balance

    @pytest.mark.asyncio
    async def test_atr_calculation(self, service):
        """Test ATR (Average True Range) calculation."""
        # Mock OHLC data for ATR calculation
        mock_ohlc_data = [
            {'high': Decimal("1.1100"), 'low': Decimal("1.1050"), 'close': Decimal("1.1080")},
            {'high': Decimal("1.1120"), 'low': Decimal("1.1070"), 'close': Decimal("1.1100")},
            {'high': Decimal("1.1110"), 'low': Decimal("1.1060"), 'close': Decimal("1.1090")},
            {'high': Decimal("1.1130"), 'low': Decimal("1.1080"), 'close': Decimal("1.1110")},
            {'high': Decimal("1.1140"), 'low': Decimal("1.1090"), 'close': Decimal("1.1120")}
        ]
        
        with patch.object(service, '_get_ohlc_data', return_value=mock_ohlc_data):
            atr = await service._calculate_atr("EURUSD", 14)
            
            assert isinstance(atr, Decimal)
            assert atr > 0
            # ATR should be reasonable for EUR/USD (typically 0.001 to 0.01)
            assert Decimal("0.0001") < atr < Decimal("0.1")

    @pytest.mark.asyncio
    async def test_comprehensive_integration_scenario(self, service):
        """Test comprehensive integration scenario with all components."""
        # Create a realistic trading scenario
        with patch.object(service, '_get_active_sizing_rule') as mock_rule:
            with patch.object(service, '_assess_market_conditions') as mock_condition:
                with patch.object(service.db.add) as mock_add:
                    with patch.object(service.db.commit) as mock_commit:
                        # Setup realistic rule
                        mock_rule.return_value = PositionSizingRule(
                            id=1,
                            name="Adaptive Strategy",
                            methodology=SizingMethodology.VOLATILITY_ADJUSTED,
                            base_size_percent=Decimal("2.5"),
                            max_size_percent=Decimal("5.0"),
                            volatility_lookback_days=20,
                            is_active=True
                        )
                        
                        # Setup realistic market conditions
                        mock_condition.return_value = MarketCondition(
                            id=1,
                            symbol="EURUSD",
                            timestamp=datetime.utcnow(),
                            volatility_regime=VolatilityRegime.NORMAL,
                            liquidity_regime=LiquidityRegime.NORMAL,
                            volatility_percentile=Decimal("45.0"),
                            liquidity_score=Decimal("80.0"),
                            correlation_adjustment=Decimal("0.95"),
                            session_adjustment=Decimal("1.05"),
                            risk_adjustment=Decimal("1.0"),
                            confidence_score=Decimal("85.0")
                        )
                        
                        # Mock volatility calculation
                        with patch.object(service, '_calculate_volatility_metrics', return_value={
                            'current_volatility': Decimal("0.012"),
                            'average_volatility': Decimal("0.015"),
                            'volatility_ratio': Decimal("0.80")
                        }):
                            result = await service.calculate_position_size(
                                symbol="EURUSD",
                                account_balance=Decimal("250000"),
                                current_price=Decimal("1.0950"),
                                strategy_id=1
                            )
                            
                            # Validate comprehensive result
                            assert result.symbol == "EURUSD"
                            assert result.methodology == SizingMethodology.VOLATILITY_ADJUSTED
                            assert result.base_position_size > 0
                            assert result.adjusted_position_size > 0
                            assert result.confidence_score > 0
                            assert result.volatility_adjustment is not None
                            assert result.liquidity_adjustment is not None
                            assert result.correlation_adjustment is not None
                            assert result.session_adjustment is not None
                            assert result.risk_adjustment is not None
                            
                            # Ensure database operations were called
                            mock_add.assert_called()
                            mock_commit.assert_called()


class TestPositionSizingModels:
    """Test suite for Position Sizing Models."""

    def test_market_condition_creation(self):
        """Test MarketCondition model creation and validation."""
        condition = MarketCondition(
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            volatility_regime=VolatilityRegime.NORMAL,
            liquidity_regime=LiquidityRegime.NORMAL,
            volatility_percentile=Decimal("50.0"),
            liquidity_score=Decimal("75.0"),
            confidence_score=Decimal("85.0")
        )
        
        assert condition.symbol == "EURUSD"
        assert condition.volatility_regime == VolatilityRegime.NORMAL
        assert condition.liquidity_regime == LiquidityRegime.NORMAL
        assert condition.confidence_score == Decimal("85.0")

    def test_position_sizing_rule_creation(self):
        """Test PositionSizingRule model creation and validation."""
        rule = PositionSizingRule(
            name="Test Strategy",
            methodology=SizingMethodology.KELLY_CRITERION,
            base_size_percent=Decimal("2.0"),
            max_size_percent=Decimal("5.0"),
            kelly_fraction=Decimal("0.25"),
            is_active=True
        )
        
        assert rule.name == "Test Strategy"
        assert rule.methodology == SizingMethodology.KELLY_CRITERION
        assert rule.base_size_percent == Decimal("2.0")
        assert rule.is_active is True

    def test_dynamic_position_size_creation(self):
        """Test DynamicPositionSize model creation and validation."""
        position_size = DynamicPositionSize(
            symbol="EURUSD",
            strategy_id=1,
            methodology=SizingMethodology.VOLATILITY_ADJUSTED,
            base_position_size=Decimal("2000.0"),
            adjusted_position_size=Decimal("1800.0"),
            account_balance=Decimal("100000"),
            current_price=Decimal("1.1000"),
            confidence_score=Decimal("85.0")
        )
        
        assert position_size.symbol == "EURUSD"
        assert position_size.methodology == SizingMethodology.VOLATILITY_ADJUSTED
        assert position_size.base_position_size == Decimal("2000.0")
        assert position_size.adjusted_position_size == Decimal("1800.0")

    def test_position_sizing_alert_creation(self):
        """Test PositionSizingAlert model creation and validation."""
        alert = PositionSizingAlert(
            symbol="EURUSD",
            alert_type=AlertType.OVERSIZED_POSITION,
            severity=AlertSeverity.HIGH,
            message="Position size exceeds maximum allowed limit",
            threshold_value=Decimal("5000.0"),
            actual_value=Decimal("7500.0"),
            strategy_id=1
        )
        
        assert alert.symbol == "EURUSD"
        assert alert.alert_type == AlertType.OVERSIZED_POSITION
        assert alert.severity == AlertSeverity.HIGH
        assert alert.threshold_value == Decimal("5000.0")

    def test_volatility_model_creation(self):
        """Test VolatilityModel model creation and validation."""
        volatility_model = VolatilityModel(
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            current_volatility=Decimal("0.015"),
            average_volatility=Decimal("0.012"),
            volatility_percentile=Decimal("75.0"),
            lookback_days=20
        )
        
        assert volatility_model.symbol == "EURUSD"
        assert volatility_model.current_volatility == Decimal("0.015")
        assert volatility_model.average_volatility == Decimal("0.012")
        assert volatility_model.lookback_days == 20

    def test_liquidity_model_creation(self):
        """Test LiquidityModel model creation and validation."""
        liquidity_model = LiquidityModel(
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            bid_ask_spread=Decimal("0.0002"),
            market_depth=Decimal("5000000"),
            liquidity_score=Decimal("80.0"),
            volume_profile=Decimal("1000000")
        )
        
        assert liquidity_model.symbol == "EURUSD"
        assert liquidity_model.bid_ask_spread == Decimal("0.0002")
        assert liquidity_model.market_depth == Decimal("5000000")
        assert liquidity_model.liquidity_score == Decimal("80.0")

    def test_position_sizing_performance_creation(self):
        """Test PositionSizingPerformance model creation and validation."""
        performance = PositionSizingPerformance(
            symbol="EURUSD",
            strategy_id=1,
            methodology=SizingMethodology.KELLY_CRITERION,
            position_size=Decimal("2500.0"),
            actual_return=Decimal("150.0"),
            expected_return=Decimal("125.0"),
            risk_adjusted_return=Decimal("0.85"),
            sharpe_ratio=Decimal("1.25")
        )
        
        assert performance.symbol == "EURUSD"
        assert performance.methodology == SizingMethodology.KELLY_CRITERION
        assert performance.position_size == Decimal("2500.0")
        assert performance.sharpe_ratio == Decimal("1.25")


class TestPositionSizingEnums:
    """Test suite for Position Sizing Enums."""

    def test_sizing_methodology_enum(self):
        """Test SizingMethodology enum values."""
        assert SizingMethodology.FIXED_PERCENT == "fixed_percent"
        assert SizingMethodology.VOLATILITY_ADJUSTED == "volatility_adjusted"
        assert SizingMethodology.ATR_BASED == "atr_based"
        assert SizingMethodology.KELLY_CRITERION == "kelly_criterion"
        assert SizingMethodology.VAR_BASED == "var_based"

    def test_volatility_regime_enum(self):
        """Test VolatilityRegime enum values."""
        assert VolatilityRegime.LOW == "low"
        assert VolatilityRegime.NORMAL == "normal"
        assert VolatilityRegime.HIGH == "high"
        assert VolatilityRegime.EXTREME == "extreme"

    def test_liquidity_regime_enum(self):
        """Test LiquidityRegime enum values."""
        assert LiquidityRegime.LOW == "low"
        assert LiquidityRegime.NORMAL == "normal"
        assert LiquidityRegime.HIGH == "high"

    def test_alert_type_enum(self):
        """Test AlertType enum values."""
        assert AlertType.OVERSIZED_POSITION == "oversized_position"
        assert AlertType.HIGH_RISK_SCENARIO == "high_risk_scenario"
        assert AlertType.LOW_CONFIDENCE == "low_confidence"
        assert AlertType.MARKET_CONDITION_CHANGE == "market_condition_change"

    def test_alert_severity_enum(self):
        """Test AlertSeverity enum values."""
        assert AlertSeverity.LOW == "low"
        assert AlertSeverity.MEDIUM == "medium"
        assert AlertSeverity.HIGH == "high"
        assert AlertSeverity.CRITICAL == "critical"


class TestPositionSizingEdgeCases:
    """Test suite for Position Sizing Edge Cases."""

    @pytest.fixture
    async def service(self, db_session: AsyncSession):
        """Create service instance with mocked dependencies."""
        return DynamicPositionSizingService(db_session)

    @pytest.mark.asyncio
    async def test_zero_account_balance_handling(self, service):
        """Test handling of zero account balance."""
        with pytest.raises(ValidationError, match="Account balance must be positive"):
            await service.calculate_position_size(
                symbol="EURUSD",
                account_balance=Decimal("0"),
                current_price=Decimal("1.1000"),
                strategy_id=1
            )

    @pytest.mark.asyncio
    async def test_negative_price_handling(self, service):
        """Test handling of negative price."""
        with pytest.raises(ValidationError, match="Current price must be positive"):
            await service.calculate_position_size(
                symbol="EURUSD",
                account_balance=Decimal("100000"),
                current_price=Decimal("-1.1000"),
                strategy_id=1
            )

    @pytest.mark.asyncio
    async def test_empty_symbol_handling(self, service):
        """Test handling of empty symbol."""
        with pytest.raises(ValidationError, match="Symbol cannot be empty"):
            await service.calculate_position_size(
                symbol="",
                account_balance=Decimal("100000"),
                current_price=Decimal("1.1000"),
                strategy_id=1
            )

    @pytest.mark.asyncio
    async def test_extreme_volatility_scenario(self, service):
        """Test handling of extreme volatility scenarios."""
        extreme_condition = MarketCondition(
            id=1,
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            volatility_regime=VolatilityRegime.EXTREME,
            liquidity_regime=LiquidityRegime.LOW,
            volatility_percentile=Decimal("99.5"),
            liquidity_score=Decimal("10.0"),
            confidence_score=Decimal("15.0")
        )
        
        sizing_rule = PositionSizingRule(
            id=1,
            name="Conservative Strategy",
            methodology=SizingMethodology.VOLATILITY_ADJUSTED,
            base_size_percent=Decimal("2.0"),
            max_size_percent=Decimal("5.0"),
            is_active=True
        )
        
        with patch.object(service, '_get_or_create_market_condition', return_value=extreme_condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sizing_rule):
                with patch.object(service, '_calculate_volatility_metrics', return_value={
                    'current_volatility': Decimal("0.050"),  # Extremely high
                    'average_volatility': Decimal("0.012"),
                    'volatility_ratio': Decimal("4.17")
                }):
                    with patch.object(service.db.add) as mock_add:
                        with patch.object(service.db.commit) as mock_commit:
                            result = await service.calculate_position_size(
                                symbol="EURUSD",
                                account_balance=Decimal("100000"),
                                current_price=Decimal("1.1000"),
                                strategy_id=1
                            )
                            
                            # Should significantly reduce position size
                            assert result.adjusted_position_size < result.base_position_size
                            # Should generate alerts
                            mock_add.assert_called()

    @pytest.mark.asyncio
    async def test_very_large_account_balance(self, service):
        """Test handling of very large account balances."""
        large_balance = Decimal("100000000")  # 100 million
        
        condition = MarketCondition(
            id=1,
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            volatility_regime=VolatilityRegime.NORMAL,
            liquidity_regime=LiquidityRegime.NORMAL,
            confidence_score=Decimal("85.0")
        )
        
        sizing_rule = PositionSizingRule(
            id=1,
            name="Large Account Strategy",
            methodology=SizingMethodology.FIXED_PERCENT,
            base_size_percent=Decimal("0.1"),  # Very small percentage
            max_size_percent=Decimal("0.5"),
            is_active=True
        )
        
        with patch.object(service, '_get_or_create_market_condition', return_value=condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sizing_rule):
                result = await service.calculate_position_size(
                    symbol="EURUSD",
                    account_balance=large_balance,
                    current_price=Decimal("1.1000"),
                    strategy_id=1
                )
                
                # Should handle large numbers correctly
                assert result.base_position_size == large_balance * Decimal("0.001")  # 0.1%
                assert result.adjusted_position_size > 0
                assert result.account_balance == large_balance

    @pytest.mark.asyncio
    async def test_market_condition_cache_behavior(self, service):
        """Test market condition caching behavior."""
        # First call should create new condition
        with patch.object(service.db.execute) as mock_execute:
            with patch.object(service.db.add) as mock_add:
                with patch.object(service.db.commit) as mock_commit:
                    # Mock no existing condition found
                    mock_execute.return_value.scalar_one_or_none.return_value = None
                    
                    condition = await service._get_or_create_market_condition("EURUSD")
                    
                    # Should create new condition
                    mock_add.assert_called()
                    assert condition.symbol == "EURUSD"

    @pytest.mark.asyncio
    async def test_concurrent_position_sizing_requests(self, service):
        """Test handling of concurrent position sizing requests."""
        import asyncio
        
        condition = MarketCondition(
            id=1,
            symbol="EURUSD",
            timestamp=datetime.utcnow(),
            volatility_regime=VolatilityRegime.NORMAL,
            liquidity_regime=LiquidityRegime.NORMAL,
            confidence_score=Decimal("85.0")
        )
        
        sizing_rule = PositionSizingRule(
            id=1,
            name="Concurrent Test Strategy",
            methodology=SizingMethodology.FIXED_PERCENT,
            base_size_percent=Decimal("2.0"),
            max_size_percent=Decimal("5.0"),
            is_active=True
        )
        
        with patch.object(service, '_get_or_create_market_condition', return_value=condition):
            with patch.object(service, '_get_active_sizing_rule', return_value=sizing_rule):
                with patch.object(service.db.add):
                    with patch.object(service.db.commit):
                        # Create multiple concurrent requests
                        tasks = [
                            service.calculate_position_size(
                                symbol="EURUSD",
                                account_balance=Decimal("100000"),
                                current_price=Decimal("1.1000"),
                                strategy_id=i
                            )
                            for i in range(1, 6)
                        ]
                        
                        results = await asyncio.gather(*tasks)
                        
                        # All requests should complete successfully
                        assert len(results) == 5
                        for result in results:
                            assert result.symbol == "EURUSD"
                            assert result.base_position_size > 0
                            assert result.adjusted_position_size > 0
