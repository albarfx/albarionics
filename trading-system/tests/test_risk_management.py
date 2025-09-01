"""
Risk Management Tests
Comprehensive test suite for risk management functionality
"""
import pytest
from decimal import Decimal
from datetime import datetime, date
from unittest.mock import Mock, patch
from sqlalchemy.orm import Session

from app.services.risk_service import RiskManagementService
from app.models.risk import (
    RiskLimits, AccountMetrics, RiskEvent, DailyRiskSummary, 
    PositionRisk, RiskLimitType, RiskStatus, PositionSizingMethod
)
from app.models.trading import Account
from app.schemas.risk import (
    RiskLimitsCreate, RiskLimitsUpdate, PositionSizeRequest,
    TradeRiskValidationRequest, EmergencyStopRequest
)
from app.core.exceptions import ValidationError


class TestRiskManagementService:
    """Test suite for RiskManagementService"""

    @pytest.fixture
    def mock_db(self):
        """Mock database session"""
        return Mock(spec=Session)

    @pytest.fixture
    def risk_service(self, mock_db):
        """Risk management service instance"""
        return RiskManagementService(mock_db)

    @pytest.fixture
    def sample_account(self):
        """Sample account for testing"""
        return Account(
            account_id="TEST123",
            broker="TestBroker",
            account_type="demo",
            currency="USD",
            balance=Decimal('10000.00'),
            equity=Decimal('10000.00'),
            is_active=True
        )

    @pytest.fixture
    def sample_risk_limits(self):
        """Sample risk limits for testing"""
        return RiskLimitsCreate(
            account_id="TEST123",
            limit_type=RiskLimitType.POSITION_SIZE,
            max_position_size=Decimal('1000.00'),
            max_daily_loss=Decimal('500.00'),
            max_drawdown_percent=Decimal('20.0'),
            risk_percent_per_trade=Decimal('2.0'),
            position_sizing_method=PositionSizingMethod.FIXED_PERCENT
        )

    # Risk Limits Tests
    @pytest.mark.asyncio
    async def test_create_risk_limits_success(self, risk_service, mock_db, sample_account, sample_risk_limits):
        """Test successful risk limits creation"""
        # Mock database queries
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        mock_db.query.return_value.filter.return_value.first.side_effect = [sample_account, None]  # Account exists, no existing limits
        
        # Mock database operations
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Create mock risk limits object
        mock_risk_limits = RiskLimits(**sample_risk_limits.dict())
        mock_risk_limits.id = 1
        mock_db.refresh.side_effect = lambda obj: setattr(obj, 'id', 1)
        
        result = await risk_service.create_risk_limits(sample_risk_limits)
        
        # Verify database operations
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_risk_limits_account_not_found(self, risk_service, mock_db, sample_risk_limits):
        """Test risk limits creation with non-existent account"""
        # Mock account not found
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(ValidationError, match="Account TEST123 not found"):
            await risk_service.create_risk_limits(sample_risk_limits)

    @pytest.mark.asyncio
    async def test_create_risk_limits_duplicate(self, risk_service, mock_db, sample_account, sample_risk_limits):
        """Test risk limits creation with existing limits"""
        # Mock existing limits
        existing_limits = RiskLimits(**sample_risk_limits.dict())
        mock_db.query.return_value.filter.return_value.first.side_effect = [sample_account, existing_limits]
        
        with pytest.raises(ValidationError, match="Active risk limit of type"):
            await risk_service.create_risk_limits(sample_risk_limits)

    # Position Sizing Tests
    @pytest.mark.asyncio
    async def test_calculate_position_size_fixed_percent(self, risk_service, mock_db, sample_account):
        """Test position size calculation using fixed percentage method"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock risk limits query
        risk_limits = [RiskLimits(
            limit_type=RiskLimitType.POSITION_SIZE,
            risk_percent_per_trade=Decimal('2.0'),
            position_sizing_method=PositionSizingMethod.FIXED_PERCENT
        )]
        mock_db.query.return_value.filter.return_value.all.return_value = risk_limits
        
        request = PositionSizeRequest(
            account_id="TEST123",
            symbol="EURUSD",
            stop_loss_pips=50,
            entry_price=Decimal('1.1000')
        )
        
        with patch.object(risk_service, '_get_pip_value', return_value=Decimal('0.0001')):
            with patch.object(risk_service, '_get_current_price', return_value=Decimal('1.1000')):
                result = await risk_service.calculate_position_size(request)
        
        assert result.sizing_method == PositionSizingMethod.FIXED_PERCENT
        assert result.account_equity == Decimal('10000.00')
        assert result.risk_percent == Decimal('2.0')
        assert result.recommended_size > 0

    @pytest.mark.asyncio
    async def test_calculate_position_size_volatility_based(self, risk_service, mock_db, sample_account):
        """Test position size calculation using volatility-based method"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock risk limits query
        risk_limits = [RiskLimits(
            limit_type=RiskLimitType.POSITION_SIZE,
            risk_percent_per_trade=Decimal('2.0'),
            position_sizing_method=PositionSizingMethod.VOLATILITY_BASED
        )]
        mock_db.query.return_value.filter.return_value.all.return_value = risk_limits
        
        request = PositionSizeRequest(
            account_id="TEST123",
            symbol="EURUSD",
            stop_loss_pips=50,
            sizing_method=PositionSizingMethod.VOLATILITY_BASED
        )
        
        with patch.object(risk_service, '_get_pip_value', return_value=Decimal('0.0001')):
            with patch.object(risk_service, '_get_current_price', return_value=Decimal('1.1000')):
                with patch.object(risk_service, '_get_symbol_volatility', return_value=Decimal('0.02')):
                    result = await risk_service.calculate_position_size(request)
        
        assert result.sizing_method == PositionSizingMethod.VOLATILITY_BASED
        assert len(result.warnings) > 0
        assert "volatility" in result.warnings[0].lower()

    @pytest.mark.asyncio
    async def test_calculate_position_size_invalid_account(self, risk_service, mock_db):
        """Test position size calculation with invalid account"""
        # Mock account not found
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        request = PositionSizeRequest(
            account_id="INVALID",
            symbol="EURUSD",
            stop_loss_pips=50
        )
        
        with pytest.raises(ValidationError, match="Account INVALID not found"):
            await risk_service.calculate_position_size(request)

    # Risk Validation Tests
    @pytest.mark.asyncio
    async def test_validate_trade_risk_success(self, risk_service, mock_db, sample_account):
        """Test successful trade risk validation"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock risk limits query
        risk_limits = [RiskLimits(
            limit_type=RiskLimitType.POSITION_SIZE,
            max_position_size=Decimal('1000.00')
        )]
        mock_db.query.return_value.filter.return_value.all.return_value = risk_limits
        
        request = TradeRiskValidationRequest(
            account_id="TEST123",
            symbol="EURUSD",
            volume=Decimal('100.00'),
            order_type="buy"
        )
        
        # Mock all validation methods to return True
        with patch.object(risk_service, '_validate_position_size') as mock_pos_size:
            with patch.object(risk_service, '_validate_daily_loss_limits') as mock_daily_loss:
                with patch.object(risk_service, '_validate_drawdown_limits') as mock_drawdown:
                    with patch.object(risk_service, '_validate_exposure_limits') as mock_exposure:
                        with patch.object(risk_service, '_validate_leverage_limits') as mock_leverage:
                            mock_pos_size.return_value = None
                            mock_daily_loss.return_value = None
                            mock_drawdown.return_value = None
                            mock_exposure.return_value = None
                            mock_leverage.return_value = None
                            
                            result = await risk_service.validate_trade_risk(request)
        
        assert result.is_valid == True
        assert result.risk_status == RiskStatus.SAFE
        assert result.position_size_valid == True
        assert result.daily_loss_valid == True
        assert result.drawdown_valid == True
        assert result.exposure_valid == True
        assert result.leverage_valid == True

    @pytest.mark.asyncio
    async def test_validate_trade_risk_position_size_exceeded(self, risk_service, mock_db, sample_account):
        """Test trade risk validation with position size limit exceeded"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock risk limits query
        risk_limits = [RiskLimits(
            limit_type=RiskLimitType.POSITION_SIZE,
            max_position_size=Decimal('50.00')  # Lower than requested volume
        )]
        mock_db.query.return_value.filter.return_value.all.return_value = risk_limits
        
        request = TradeRiskValidationRequest(
            account_id="TEST123",
            symbol="EURUSD",
            volume=Decimal('100.00'),  # Exceeds limit
            order_type="buy"
        )
        
        # Mock validation methods
        async def mock_validate_position_size(req, acc, limits, result):
            result.position_size_valid = False
            result.errors.append("Position size exceeds maximum limit")
        
        with patch.object(risk_service, '_validate_position_size', side_effect=mock_validate_position_size):
            with patch.object(risk_service, '_validate_daily_loss_limits'):
                with patch.object(risk_service, '_validate_drawdown_limits'):
                    with patch.object(risk_service, '_validate_exposure_limits'):
                        with patch.object(risk_service, '_validate_leverage_limits'):
                            result = await risk_service.validate_trade_risk(request)
        
        assert result.is_valid == False
        assert result.position_size_valid == False
        assert len(result.errors) > 0

    # Account Metrics Tests
    @pytest.mark.asyncio
    async def test_update_account_metrics_success(self, risk_service, mock_db, sample_account):
        """Test successful account metrics update"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock existing metrics query (no existing metrics)
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        
        # Mock database operations
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Mock _calculate_account_metrics
        with patch.object(risk_service, '_calculate_account_metrics') as mock_calc:
            mock_calc.return_value = {
                'equity': Decimal('10000.00'),
                'balance': Decimal('10000.00'),
                'margin_used': Decimal('0'),
                'margin_free': Decimal('10000.00'),
                'margin_level': Decimal('100'),
                'current_drawdown': Decimal('0'),
                'max_drawdown': Decimal('0'),
                'daily_pnl': Decimal('0'),
                'unrealized_pnl': Decimal('0'),
                'realized_pnl': Decimal('0'),
                'total_positions': 0,
                'long_positions': 0,
                'short_positions': 0,
                'total_exposure': Decimal('0'),
                'risk_score': Decimal('0'),
                'risk_status': RiskStatus.SAFE
            }
            
            with patch.object(risk_service, '_check_risk_events'):
                result = await risk_service.update_account_metrics("TEST123")
        
        # Verify database operations
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    # Emergency Stop Tests
    @pytest.mark.asyncio
    async def test_emergency_stop_success(self, risk_service, mock_db, sample_account):
        """Test successful emergency stop execution"""
        # Mock database queries and operations
        mock_db.query.return_value.filter.return_value.all.return_value = []  # No positions
        mock_db.add = Mock()
        mock_db.commit = Mock()
        
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        request = EmergencyStopRequest(
            account_id="TEST123",
            reason="Test emergency stop",
            close_positions=True,
            cancel_orders=True,
            disable_trading=True
        )
        
        with patch.object(risk_service, '_cancel_pending_orders', return_value=0):
            result = await risk_service.emergency_stop(request)
        
        assert result.success == True
        assert result.trading_disabled == True
        assert "Emergency stop completed" in result.message
        
        # Verify risk event was created
        mock_db.add.assert_called()
        mock_db.commit.assert_called()

    # Helper Methods Tests
    def test_get_account_risk_limits(self, risk_service):
        """Test risk limits extraction to dictionary"""
        risk_limits = [
            RiskLimits(
                limit_type=RiskLimitType.POSITION_SIZE,
                max_position_size=Decimal('1000.00'),
                risk_percent_per_trade=Decimal('2.0'),
                position_sizing_method=PositionSizingMethod.FIXED_PERCENT
            ),
            RiskLimits(
                limit_type=RiskLimitType.DAILY_LOSS,
                max_daily_loss=Decimal('500.00'),
                risk_percent_per_trade=Decimal('2.0'),
                position_sizing_method=PositionSizingMethod.FIXED_PERCENT
            )
        ]
        
        result = risk_service._get_account_risk_limits(risk_limits)
        
        assert result['max_position_size'] == Decimal('1000.00')
        assert result['max_daily_loss'] == Decimal('500.00')
        assert result['risk_percent_per_trade'] == Decimal('2.0')
        assert result['position_sizing_method'] == PositionSizingMethod.FIXED_PERCENT

    @pytest.mark.asyncio
    async def test_calculate_stop_loss_distance_from_price(self, risk_service):
        """Test stop loss distance calculation from prices"""
        request = PositionSizeRequest(
            account_id="TEST123",
            symbol="EURUSD",
            entry_price=Decimal('1.1000'),
            stop_loss_price=Decimal('1.0950')
        )
        
        result = await risk_service._calculate_stop_loss_distance(request)
        
        assert result == Decimal('0.0050')

    @pytest.mark.asyncio
    async def test_calculate_stop_loss_distance_from_pips(self, risk_service):
        """Test stop loss distance calculation from pips"""
        request = PositionSizeRequest(
            account_id="TEST123",
            symbol="EURUSD",
            stop_loss_pips=50
        )
        
        with patch.object(risk_service, '_get_pip_value', return_value=Decimal('0.0001')):
            result = await risk_service._calculate_stop_loss_distance(request)
        
        assert result == Decimal('0.0050')

    @pytest.mark.asyncio
    async def test_calculate_stop_loss_distance_missing(self, risk_service):
        """Test stop loss distance calculation with missing parameters"""
        request = PositionSizeRequest(
            account_id="TEST123",
            symbol="EURUSD"
        )
        
        with pytest.raises(ValidationError, match="Either stop_loss_price or stop_loss_pips must be provided"):
            await risk_service._calculate_stop_loss_distance(request)

    # VaR Calculation Tests
    @pytest.mark.asyncio
    async def test_calculate_portfolio_var(self, risk_service, mock_db, sample_account):
        """Test Value at Risk calculation"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        result = await risk_service.calculate_portfolio_var("TEST123", Decimal('0.95'), 1)
        
        assert result > 0
        assert isinstance(result, Decimal)

    @pytest.mark.asyncio
    async def test_calculate_portfolio_var_no_account(self, risk_service, mock_db):
        """Test VaR calculation with non-existent account"""
        # Mock account not found
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        result = await risk_service.calculate_portfolio_var("INVALID", Decimal('0.95'), 1)
        
        assert result == Decimal('0')

    # Risk Event Tests
    @pytest.mark.asyncio
    async def test_get_risk_events(self, risk_service, mock_db):
        """Test getting risk events for account"""
        # Mock risk events query
        mock_events = [
            RiskEvent(
                id=1,
                account_id="TEST123",
                event_type=RiskLimitType.DAILY_LOSS,
                risk_status=RiskStatus.BREACH,
                current_value=Decimal('600.00'),
                limit_value=Decimal('500.00'),
                is_resolved=False
            )
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = mock_events
        
        result = await risk_service.get_risk_events("TEST123", limit=50, resolved=False)
        
        assert len(result) == 1
        assert result[0].account_id == "TEST123"
        assert result[0].is_resolved == False

    @pytest.mark.asyncio
    async def test_resolve_risk_event(self, risk_service, mock_db):
        """Test resolving a risk event"""
        # Mock risk event
        mock_event = RiskEvent(
            id=1,
            account_id="TEST123",
            event_type=RiskLimitType.DAILY_LOSS,
            risk_status=RiskStatus.BREACH,
            current_value=Decimal('600.00'),
            limit_value=Decimal('500.00'),
            is_resolved=False
        )
        mock_db.query.return_value.filter.return_value.first.return_value = mock_event
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        result = await risk_service.resolve_risk_event(1, "Manual resolution")
        
        assert mock_event.is_resolved == True
        assert mock_event.resolution_time is not None
        assert "Manual resolution" in mock_event.message
        mock_db.commit.assert_called_once()

    # Daily Risk Summary Tests
    @pytest.mark.asyncio
    async def test_create_daily_risk_summary(self, risk_service, mock_db, sample_account):
        """Test creating daily risk summary"""
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock database operations
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        summary_date = date.today()
        result = await risk_service.create_daily_risk_summary("TEST123", summary_date)
        
        # Verify database operations
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    # Position Risk Tests
    @pytest.mark.asyncio
    async def test_update_position_risk_new(self, risk_service, mock_db, sample_account):
        """Test updating position risk for new position"""
        # Mock position risk query (no existing record)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock database operations
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        result = await risk_service.update_position_risk(
            account_id="TEST123",
            position_ticket="12345",
            symbol="EURUSD",
            volume=Decimal('1.0'),
            open_price=Decimal('1.1000'),
            current_price=Decimal('1.1050'),
            unrealized_pnl=Decimal('50.00')
        )
        
        # Verify database operations
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_position_risk_existing(self, risk_service, mock_db, sample_account):
        """Test updating position risk for existing position"""
        # Mock existing position risk
        mock_position_risk = PositionRisk(
            account_id="TEST123",
            position_ticket="12345",
            symbol="EURUSD",
            volume=Decimal('1.0'),
            open_price=Decimal('1.1000'),
            current_price=Decimal('1.1000'),
            unrealized_pnl=Decimal('0.00'),
            position_value=Decimal('1.1000'),
            risk_amount=Decimal('0.00'),
            risk_percent=Decimal('0.00')
        )
        mock_db.query.return_value.filter.return_value.first.return_value = mock_position_risk
        
        # Mock account query
        mock_db.query.return_value.filter.return_value.first.return_value = sample_account
        
        # Mock database operations
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        result = await risk_service.update_position_risk(
            account_id="TEST123",
            position_ticket="12345",
            symbol="EURUSD",
            volume=Decimal('1.0'),
            open_price=Decimal('1.1000'),
            current_price=Decimal('1.1050'),
            unrealized_pnl=Decimal('50.00')
        )
        
        # Verify position was updated
        assert mock_position_risk.current_price == Decimal('1.1050')
        assert mock_position_risk.unrealized_pnl == Decimal('50.00')
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()


class TestRiskValidationIntegration:
    """Integration tests for risk validation"""

    @pytest.mark.asyncio
    async def test_full_risk_validation_workflow(self):
        """Test complete risk validation workflow"""
        # This would be an integration test that tests the full workflow
        # from trade request to risk validation to position monitoring
        pass

    @pytest.mark.asyncio
    async def test_emergency_stop_integration(self):
        """Test emergency stop integration with position management"""
        # This would test the integration between emergency stop
        # and actual position/order management
        pass


class TestRiskCalculations:
    """Tests for risk calculation algorithms"""

    def test_fixed_percent_position_sizing(self):
        """Test fixed percentage position sizing calculation"""
        account_equity = Decimal('10000.00')
        risk_percent = Decimal('2.0')
        stop_loss_distance = Decimal('0.0050')
        
        risk_amount = account_equity * (risk_percent / Decimal('100'))
        position_size = risk_amount / stop_loss_distance
        
        assert risk_amount == Decimal('200.00')
        assert position_size == Decimal('40000.00')

    def test_volatility_adjustment(self):
        """Test volatility-based position size adjustment"""
        base_risk_amount = Decimal('200.00')
        volatility = Decimal('0.02')  # 2% volatility
        
        volatility_adjustment = Decimal('1.0') / (Decimal('1.0') + volatility)
        adjusted_risk = base_risk_amount * volatility_adjustment
        
        expected_adjustment = Decimal('1.0') / Decimal('1.02')
        expected_risk = base_risk_amount * expected_adjustment
        
        assert abs(adjusted_risk - expected_risk) < Decimal('0.01')

    def test_kelly_criterion_calculation(self):
        """Test Kelly Criterion position sizing"""
        win_rate = Decimal('0.6')  # 60% win rate
        avg_win = Decimal('100.00')
        avg_loss = Decimal('50.00')
        
        b = avg_win / avg_loss  # 2.0
        p = win_rate  # 0.6
        q = Decimal('1.0') - win_rate  # 0.4
        
        kelly_fraction = (b * p - q) / b
        expected_kelly = (Decimal('2.0') * Decimal('0.6') - Decimal('0.4')) / Decimal('2.0')
        
        assert kelly_fraction == expected_kelly
        assert kelly_fraction == Decimal('0.4')  # 40% of capital

    def test_var_calculation_simplified(self):
        """Test simplified VaR calculation"""
        portfolio_value = Decimal('10000.00')
        daily_volatility = Decimal('0.02')  # 2%
        z_score_95 = Decimal('1.645')  # 95% confidence
        time_horizon = 1  # 1 day
        
        var_amount = portfolio_value * daily_volatility * z_score_95 * Decimal(str(time_horizon ** 0.5))
        expected_var = Decimal('10000.00') * Decimal('0.02') * Decimal('1.645') * Decimal('1.0')
        
        assert var_amount == expected_var
        assert var_amount == Decimal('329.00')


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
