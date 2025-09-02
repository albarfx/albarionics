"""
Test suite for Execution Quality Monitoring system.
Tests slippage analysis, execution quality assessment, and venue performance tracking.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from decimal import Decimal
import uuid

from app.services.execution_quality_service import ExecutionQualityService
from app.models.execution_quality import (
    TradeExecution, SlippageAnalysis, ExecutionBenchmark, ExecutionAlert,
    VenuePerformance, ExecutionCostAnalysis,
    ExecutionVenue, ExecutionQuality, OrderType
)


class TestExecutionQualityService:
    """Test cases for Execution Quality Service."""
    
    @pytest.fixture
    def execution_quality_service(self):
        """Create execution quality service instance."""
        return ExecutionQualityService()
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def sample_execution_data(self):
        """Create sample execution data for testing."""
        return {
            'trade_id': 'TEST_TRADE_001',
            'account_id': 'TEST_ACCOUNT',
            'symbol': 'EURUSD',
            'order_type': 'market',
            'side': 'buy',
            'volume': 1.0,
            'executed_price': 1.1050,
            'market_price_at_request': 1.1048,
            'market_price_at_execution': 1.1049,
            'order_timestamp': datetime.utcnow() - timedelta(seconds=5),
            'execution_timestamp': datetime.utcnow(),
            'execution_latency_ms': 150,
            'execution_venue': 'ecn',
            'bid_price': 1.1048,
            'ask_price': 1.1050,
            'spread': 0.0002,
            'market_volatility': 0.0015,
            'commission': 2.50,
            'swap': 0.0,
            'fill_ratio': 1.0,
            'reject_count': 0,
            'requote_count': 0
        }
    
    @pytest.fixture
    def sample_limit_order_data(self):
        """Create sample limit order execution data."""
        return {
            'trade_id': 'TEST_LIMIT_001',
            'account_id': 'TEST_ACCOUNT',
            'symbol': 'GBPUSD',
            'order_type': 'limit',
            'side': 'sell',
            'volume': 0.5,
            'requested_price': 1.2500,
            'executed_price': 1.2498,
            'market_price_at_request': 1.2502,
            'market_price_at_execution': 1.2499,
            'order_timestamp': datetime.utcnow() - timedelta(minutes=2),
            'execution_timestamp': datetime.utcnow(),
            'execution_latency_ms': 75,
            'execution_venue': 'broker_a',
            'bid_price': 1.2498,
            'ask_price': 1.2500,
            'spread': 0.0002,
            'commission': 1.25,
            'fill_ratio': 1.0
        }
    
    @pytest.mark.asyncio
    async def test_record_trade_execution_market_order(
        self, 
        execution_quality_service, 
        mock_session, 
        sample_execution_data
    ):
        """Test recording a market order execution."""
        # Mock session operations
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        execution = await execution_quality_service.record_trade_execution(
            mock_session, sample_execution_data
        )
        
        # Verify execution record creation
        assert execution.trade_id == 'TEST_TRADE_001'
        assert execution.symbol == 'EURUSD'
        assert execution.order_type == OrderType.MARKET
        assert execution.side == 'buy'
        assert execution.volume == Decimal('1.0')
        assert execution.executed_price == Decimal('1.1050')
        assert execution.execution_venue == ExecutionVenue.ECN
        
        # Verify slippage calculations
        # Market slippage = executed_price - market_price_at_request = 1.1050 - 1.1048 = 0.0002
        assert execution.market_slippage == Decimal('0.0002')
        # For EURUSD, pip = 0.0001, so 0.0002 = 2.0 pips
        assert execution.slippage_pips == Decimal('2.0')
        
        # Verify execution quality assessment
        # 2.0 pips slippage should be VERY_POOR (> 2.0 pips threshold)
        assert execution.execution_quality == ExecutionQuality.VERY_POOR
        
        # Verify session operations
        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_record_trade_execution_limit_order(
        self, 
        execution_quality_service, 
        mock_session, 
        sample_limit_order_data
    ):
        """Test recording a limit order execution."""
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        execution = await execution_quality_service.record_trade_execution(
            mock_session, sample_limit_order_data
        )
        
        # Verify limit order specific calculations
        assert execution.order_type == OrderType.LIMIT
        assert execution.requested_price == Decimal('1.2500')
        
        # Price slippage = executed_price - requested_price = 1.2498 - 1.2500 = -0.0002 (favorable)
        assert execution.price_slippage == Decimal('-0.0002')
        
        # Market slippage = executed_price - market_price_at_request = 1.2498 - 1.2502 = -0.0004 (favorable)
        assert execution.market_slippage == Decimal('-0.0004')
        
        # For GBPUSD, pip = 0.0001, so -0.0004 = -4.0 pips (favorable slippage)
        assert execution.slippage_pips == Decimal('-4.0')
        
        # 4.0 pips absolute slippage should be VERY_POOR
        assert execution.execution_quality == ExecutionQuality.VERY_POOR
    
    @pytest.mark.asyncio
    async def test_execution_quality_classification(self, execution_quality_service):
        """Test execution quality classification based on slippage."""
        # Test excellent execution (< 0.1 pips)
        quality = await execution_quality_service._determine_execution_quality(Decimal('0.05'))
        assert quality == ExecutionQuality.EXCELLENT
        
        # Test good execution (0.1-0.5 pips)
        quality = await execution_quality_service._determine_execution_quality(Decimal('0.3'))
        assert quality == ExecutionQuality.GOOD
        
        # Test fair execution (0.5-1.0 pips)
        quality = await execution_quality_service._determine_execution_quality(Decimal('0.8'))
        assert quality == ExecutionQuality.FAIR
        
        # Test poor execution (1.0-2.0 pips)
        quality = await execution_quality_service._determine_execution_quality(Decimal('1.5'))
        assert quality == ExecutionQuality.POOR
        
        # Test very poor execution (> 2.0 pips)
        quality = await execution_quality_service._determine_execution_quality(Decimal('3.0'))
        assert quality == ExecutionQuality.VERY_POOR
        
        # Test negative slippage (favorable)
        quality = await execution_quality_service._determine_execution_quality(Decimal('-0.3'))
        assert quality == ExecutionQuality.GOOD
    
    @pytest.mark.asyncio
    async def test_slippage_metrics_calculation(self, execution_quality_service):
        """Test slippage metrics calculation for different currency pairs."""
        # Test EURUSD (4 decimal places, pip = 0.0001)
        execution_data = {
            'symbol': 'EURUSD',
            'executed_price': 1.1050,
            'market_price_at_request': 1.1048,
            'requested_price': 1.1049
        }
        
        metrics = await execution_quality_service._calculate_slippage_metrics(execution_data)
        
        # Market slippage = 1.1050 - 1.1048 = 0.0002
        assert metrics['market_slippage'] == Decimal('0.0002')
        # Price slippage = 1.1050 - 1.1049 = 0.0001
        assert metrics['price_slippage'] == Decimal('0.0001')
        # Pips = 0.0002 / 0.0001 = 2.0 pips
        assert metrics['slippage_pips'] == Decimal('2.0')
        # BPS = (0.0002 / 1.1048) * 10000 ≈ 1.81 bps
        assert abs(float(metrics['slippage_bps']) - 1.81) < 0.01
    
    @pytest.mark.asyncio
    async def test_slippage_metrics_jpy_pairs(self, execution_quality_service):
        """Test slippage metrics calculation for JPY pairs."""
        # Test USDJPY (2 decimal places, pip = 0.01)
        execution_data = {
            'symbol': 'USDJPY',
            'executed_price': 150.25,
            'market_price_at_request': 150.20,
            'requested_price': None  # Market order
        }
        
        metrics = await execution_quality_service._calculate_slippage_metrics(execution_data)
        
        # Market slippage = 150.25 - 150.20 = 0.05
        assert metrics['market_slippage'] == Decimal('0.05')
        # Price slippage = 0 (market order)
        assert metrics['price_slippage'] == Decimal('0')
        # Pips = 0.05 / 0.01 = 5.0 pips
        assert metrics['slippage_pips'] == Decimal('5.0')
    
    @pytest.mark.asyncio
    async def test_analyze_slippage(self, execution_quality_service, mock_session):
        """Test slippage analysis for a symbol."""
        # Create mock executions
        mock_executions = []
        for i in range(10):
            execution = TradeExecution(
                id=uuid.uuid4(),
                trade_id=f'TRADE_{i:03d}',
                account_id='TEST_ACCOUNT',
                symbol='EURUSD',
                order_type=OrderType.MARKET,
                side='buy',
                volume=Decimal('1.0'),
                executed_price=Decimal('1.1050'),
                market_price_at_request=Decimal('1.1048'),
                market_price_at_execution=Decimal('1.1049'),
                price_slippage=Decimal('0'),
                market_slippage=Decimal('0.0002'),
                slippage_pips=Decimal(str(i * 0.5)),  # Varying slippage
                slippage_bps=Decimal('1.8'),
                order_timestamp=datetime.utcnow(),
                execution_timestamp=datetime.utcnow(),
                execution_latency_ms=100,
                execution_venue=ExecutionVenue.ECN,
                execution_quality=ExecutionQuality.GOOD,
                total_cost=Decimal('2.50'),
                fill_ratio=Decimal('1.0')
            )
            mock_executions.append(execution)
        
        # Mock database query
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = mock_executions
        mock_session.execute.return_value = mock_result
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        analysis = await execution_quality_service.analyze_slippage(
            mock_session, 'EURUSD', 'TEST_ACCOUNT'
        )
        
        # Verify analysis results
        assert analysis.symbol == 'EURUSD'
        assert analysis.account_id == 'TEST_ACCOUNT'
        assert analysis.total_executions == 10
        assert analysis.total_volume == 10.0  # 10 trades * 1.0 volume each
        
        # Verify slippage statistics
        # Slippage pips: [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]
        # Mean = 2.25, Median = 2.25, Max = 4.5, Min = 0
        assert float(analysis.avg_slippage_pips) == 2.25
        assert float(analysis.median_slippage_pips) == 2.25
        assert float(analysis.max_slippage_pips) == 4.5
        assert float(analysis.min_slippage_pips) == 0.0
        
        # Verify distribution counts
        assert analysis.positive_slippage_count == 9  # All except first (0)
        assert analysis.negative_slippage_count == 0
        assert analysis.zero_slippage_count == 1
    
    @pytest.mark.asyncio
    async def test_execution_alerts_high_slippage(
        self, 
        execution_quality_service, 
        mock_session
    ):
        """Test execution alerts for high slippage."""
        # Create execution with high slippage
        execution = TradeExecution(
            id=uuid.uuid4(),
            trade_id='HIGH_SLIPPAGE_TRADE',
            account_id='TEST_ACCOUNT',
            symbol='EURUSD',
            order_type=OrderType.MARKET,
            side='buy',
            volume=Decimal('1.0'),
            executed_price=Decimal('1.1080'),
            market_price_at_request=Decimal('1.1050'),
            market_price_at_execution=Decimal('1.1070'),
            price_slippage=Decimal('0'),
            market_slippage=Decimal('0.0030'),
            slippage_pips=Decimal('30.0'),  # Very high slippage
            slippage_bps=Decimal('27.27'),
            order_timestamp=datetime.utcnow(),
            execution_timestamp=datetime.utcnow(),
            execution_latency_ms=100,
            execution_venue=ExecutionVenue.ECN,
            execution_quality=ExecutionQuality.VERY_POOR,
            total_cost=Decimal('2.50'),
            fill_ratio=Decimal('1.0'),
            reject_count=0,
            requote_count=0
        )
        
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        # Test alert creation
        await execution_quality_service._check_execution_alerts(mock_session, execution)
        
        # Verify alert was created (mock_session.add should be called for the alert)
        assert mock_session.add.call_count >= 1  # At least one alert created
        mock_session.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execution_alerts_high_latency(
        self, 
        execution_quality_service, 
        mock_session
    ):
        """Test execution alerts for high latency."""
        # Create execution with high latency
        execution = TradeExecution(
            id=uuid.uuid4(),
            trade_id='HIGH_LATENCY_TRADE',
            account_id='TEST_ACCOUNT',
            symbol='EURUSD',
            order_type=OrderType.MARKET,
            side='buy',
            volume=Decimal('1.0'),
            executed_price=Decimal('1.1050'),
            market_price_at_request=Decimal('1.1048'),
            market_price_at_execution=Decimal('1.1049'),
            price_slippage=Decimal('0'),
            market_slippage=Decimal('0.0002'),
            slippage_pips=Decimal('2.0'),
            slippage_bps=Decimal('1.8'),
            order_timestamp=datetime.utcnow(),
            execution_timestamp=datetime.utcnow(),
            execution_latency_ms=2500,  # Very high latency
            execution_venue=ExecutionVenue.ECN,
            execution_quality=ExecutionQuality.VERY_POOR,
            total_cost=Decimal('2.50'),
            fill_ratio=Decimal('1.0'),
            reject_count=0,
            requote_count=0
        )
        
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        await execution_quality_service._check_execution_alerts(mock_session, execution)
        
        # Verify alert was created
        assert mock_session.add.call_count >= 1
        mock_session.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execution_alerts_poor_fill(
        self, 
        execution_quality_service, 
        mock_session
    ):
        """Test execution alerts for poor fill ratio."""
        # Create execution with poor fill ratio
        execution = TradeExecution(
            id=uuid.uuid4(),
            trade_id='POOR_FILL_TRADE',
            account_id='TEST_ACCOUNT',
            symbol='EURUSD',
            order_type=OrderType.LIMIT,
            side='buy',
            volume=Decimal('1.0'),
            executed_price=Decimal('1.1050'),
            market_price_at_request=Decimal('1.1048'),
            market_price_at_execution=Decimal('1.1049'),
            price_slippage=Decimal('0'),
            market_slippage=Decimal('0.0002'),
            slippage_pips=Decimal('2.0'),
            slippage_bps=Decimal('1.8'),
            order_timestamp=datetime.utcnow(),
            execution_timestamp=datetime.utcnow(),
            execution_latency_ms=100,
            execution_venue=ExecutionVenue.ECN,
            execution_quality=ExecutionQuality.VERY_POOR,
            total_cost=Decimal('2.50'),
            fill_ratio=Decimal('0.75'),  # Poor fill ratio
            reject_count=0,
            requote_count=0
        )
        
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        await execution_quality_service._check_execution_alerts(mock_session, execution)
        
        # Verify alert was created
        assert mock_session.add.call_count >= 1
        mock_session.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_implementation_shortfall_calculation(
        self, 
        execution_quality_service, 
        mock_session
    ):
        """Test implementation shortfall calculation."""
        execution_id = str(uuid.uuid4())
        
        # Create mock execution
        mock_execution = TradeExecution(
            id=execution_id,
            trade_id='SHORTFALL_TEST',
            account_id='TEST_ACCOUNT',
            symbol='EURUSD',
            order_type=OrderType.MARKET,
            side='buy',
            volume=Decimal('1.0'),
            executed_price=Decimal('1.1055'),  # Final execution price
            commission=Decimal('2.50'),
            spread=Decimal('0.0002'),
            total_cost=Decimal('2.50')
        )
        
        # Mock database query
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = mock_execution
        mock_session.execute.return_value = mock_result
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        # Test implementation shortfall calculation
        arrival_price = 1.1050  # Price when decision was made
        decision_price = 1.1052  # Price when order was submitted
        
        cost_analysis = await execution_quality_service.calculate_implementation_shortfall(
            mock_session, execution_id, arrival_price, decision_price
        )
        
        # Verify cost analysis
        assert cost_analysis.execution_id == execution_id
        assert cost_analysis.symbol == 'EURUSD'
        assert cost_analysis.arrival_price == Decimal('1.1050')
        assert cost_analysis.decision_price == Decimal('1.1052')
        assert cost_analysis.execution_price == Decimal('1.1055')
        
        # Verify shortfall calculations
        # Decision shortfall = (1.1052 - 1.1050) / 1.1050 * 10000 ≈ 1.81 bps
        assert abs(float(cost_analysis.decision_shortfall) - 1.81) < 0.1
        
        # Execution shortfall = (1.1055 - 1.1052) / 1.1052 * 10000 ≈ 2.71 bps
        assert abs(float(cost_analysis.execution_shortfall) - 2.71) < 0.1
        
        # Total shortfall = (1.1055 - 1.1050) / 1.1050 * 10000 ≈ 4.52 bps
        assert abs(float(cost_analysis.total_shortfall) - 4.52) < 0.1
        
        # Verify cost components are calculated
        assert float(cost_analysis.commission_cost) > 0
        assert float(cost_analysis.spread_cost) > 0
        assert float(cost_analysis.market_impact_cost) > 0
        assert float(cost_analysis.timing_cost) > 0
        
        # Verify total costs
        assert float(cost_analysis.total_explicit_cost) > 0
        assert float(cost_analysis.total_implicit_cost) > 0
        assert float(cost_analysis.total_execution_cost) > 0
    
    @pytest.mark.asyncio
    async def test_get_venue_performance(self, execution_quality_service, mock_session):
        """Test getting venue performance metrics."""
        # Create mock venue performance records
        mock_performances = [
            VenuePerformance(
                id=uuid.uuid4(),
                execution_venue=ExecutionVenue.ECN,
                symbol='EURUSD',
                performance_date=datetime.utcnow(),
                period_type='daily',
                total_trades=100,
                total_volume=Decimal('150.0'),
                avg_trade_size=Decimal('1.5'),
                avg_slippage_pips=Decimal('0.8'),
                median_slippage_pips=Decimal('0.6'),
                avg_latency_ms=120,
                median_latency_ms=100,
                avg_fill_ratio=Decimal('0.98'),
                reject_rate=Decimal('0.02'),
                performance_score=Decimal('85.5')
            ),
            VenuePerformance(
                id=uuid.uuid4(),
                execution_venue=ExecutionVenue.BROKER_A,
                symbol='EURUSD',
                performance_date=datetime.utcnow(),
                period_type='daily',
                total_trades=80,
                total_volume=Decimal('120.0'),
                avg_trade_size=Decimal('1.5'),
                avg_slippage_pips=Decimal('1.2'),
                median_slippage_pips=Decimal('1.0'),
                avg_latency_ms=200,
                median_latency_ms=180,
                avg_fill_ratio=Decimal('0.95'),
                reject_rate=Decimal('0.05'),
                performance_score=Decimal('75.2')
            )
        ]
        
        # Mock database query
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = mock_performances
        mock_session.execute.return_value = mock_result
        
        performances = await execution_quality_service.get_venue_performance(
            mock_session, symbol='EURUSD', period_days=30
        )
        
        # Verify results
        assert len(performances) == 2
        assert performances[0].execution_venue == ExecutionVenue.ECN
        assert performances[1].execution_venue == ExecutionVenue.BROKER_A
        
        # Verify performance metrics
        assert float(performances[0].performance_score) > float(performances[1].performance_score)
        assert float(performances[0].avg_slippage_pips) < float(performances[1].avg_slippage_pips)
        assert performances[0].avg_latency_ms < performances[1].avg_latency_ms
    
    @pytest.mark.asyncio
    async def test_get_execution_alerts(self, execution_quality_service, mock_session):
        """Test getting execution alerts."""
        # Create mock alerts
        mock_alerts = [
            ExecutionAlert(
                id=uuid.uuid4(),
                execution_id=uuid.uuid4(),
                alert_type='high_slippage',
                severity='high',
                threshold_value=Decimal('2.0'),
                actual_value=Decimal('5.5'),
                deviation_percentage=Decimal('175.0'),
                symbol='EURUSD',
                account_id='TEST_ACCOUNT',
                execution_venue=ExecutionVenue.ECN,
                is_acknowledged=False,
                is_resolved=False,
                created_at=datetime.utcnow()
            ),
            ExecutionAlert(
                id=uuid.uuid4(),
                execution_id=uuid.uuid4(),
                alert_type='high_latency',
                severity='medium',
                threshold_value=Decimal('1000'),
                actual_value=Decimal('1500'),
                deviation_percentage=Decimal('50.0'),
                symbol='GBPUSD',
                account_id='TEST_ACCOUNT',
                execution_venue=ExecutionVenue.BROKER_A,
                is_acknowledged=False,
                is_resolved=False,
                created_at=datetime.utcnow()
            )
        ]
        
        # Mock database query
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = mock_alerts
        mock_session.execute.return_value = mock_result
        
        alerts = await execution_quality_service.get_execution_alerts(
            mock_session, unresolved_only=True
        )
        
        # Verify results
        assert len(alerts) == 2
        assert alerts[0].alert_type == 'high_slippage'
        assert alerts[1].alert_type == 'high_latency'
        assert all(not alert.is_resolved for alert in alerts)
    
    @pytest.mark.asyncio
    async def test_pip_value_calculation(self, execution_quality_service):
        """Test pip value calculation for different currency pairs."""
        # Test major pairs (4 decimal places)
        assert execution_quality_service._pip_values['EURUSD'] == 0.0001
        assert execution_quality_service._pip_values['GBPUSD'] == 0.0001
        assert execution_quality_service._pip_values['AUDUSD'] == 0.0001
        
        # Test JPY pairs (2 decimal places)
        assert execution_quality_service._pip_values['USDJPY'] == 0.01
        assert execution_quality_service._pip_values['EURJPY'] == 0.01
        assert execution_quality_service._pip_values['GBPJPY'] == 0.01
        
        # Test default value for unknown pairs
        assert execution_quality_service._pip_values['DEFAULT'] == 0.0001
    
    @pytest.mark.asyncio
    async def test_cost_calculations(self, execution_quality_service):
        """Test various cost calculation methods."""
        # Test commission cost calculation
        commission_bps = execution_quality_service._calculate_commission_bps(
            commission=2.50, volume=1.0, price=1.1050
        )
        # Commission BPS = (2.50 / (1.0 * 1.1050)) * 10000 ≈ 226.24 bps
        assert abs(commission_bps - 226.24) < 0.1
        
        # Test spread cost calculation
        spread_bps = execution_quality_service._calculate_spread_bps(
            spread=0.0002, price=1.1050
        )
        # Spread BPS = (0.0002 / 2 / 1.1050) * 10000 ≈ 0.90 bps
        assert abs(spread_bps - 0.90) < 0.1
        
        # Test price difference calculation
        price_diff_bps = execution_quality_service._calculate_price_difference_bps(
            price1=1.1055, price2=1.1050, symbol='EURUSD'
        )
        # Price diff BPS = ((1.1055 - 1.1050) / 1.1050) * 10000 ≈ 4.52 bps
        assert abs(price_diff_bps - 4.52) < 0.1


class TestExecutionQualityIntegration:
    """Integration tests for execution quality monitoring."""
    
    @pytest.mark.asyncio
    async def test_complete_execution_workflow(self):
        """Test complete execution quality monitoring workflow."""
        execution_service = ExecutionQualityService()
        mock_session = AsyncMock()
        
        # Mock session operations
        mock_session.add = AsyncMock()
        mock_session.flush = AsyncMock()
        
        # Test execution data with poor quality
        execution_data = {
            'trade_id': 'WORKFLOW_TEST_001',
            'account_id': 'TEST_ACCOUNT',
            'symbol': 'EURUSD',
            'order_type': 'market',
            'side': 'buy',
            'volume': 2.0,
            'executed_price': 1.1080,  # Poor execution price
            'market_price_at_request': 1.1050,  # Much better price at request
            'market_price_at_execution': 1.1070,
            'order_timestamp': datetime.utcnow() - timedelta(seconds=10),
            'execution_timestamp': datetime.utcnow(),
            'execution_latency_ms': 2000,  # High latency
            'execution_venue': 'broker_a',
            'bid_price': 1.1078,
            'ask_price': 1.1080,
            'spread': 0.0002,
            'commission': 5.00,
            'fill_ratio': 0.85,  # Poor fill
            'reject_count': 1,
            'requote_count': 2
        }
        
        # Record execution
        execution = await execution_service.record_trade_execution(
            mock_session, execution_data
        )
        
        #
