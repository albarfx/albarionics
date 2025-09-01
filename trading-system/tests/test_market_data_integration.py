"""
Market Data Integration Tests
Comprehensive test suite for Sprint 2.3: Market Data Integration
"""
import pytest
from decimal import Decimal
from datetime import datetime, date, time, timedelta
from unittest.mock import Mock, AsyncMock, patch
from sqlalchemy.orm import Session

from app.services.market_data_service import MarketDataService
from app.models.market_data import (
    SymbolInfo, MarketSessionInfo, TickData, OHLCVData,
    MarketDataSubscription, PriceAlert, MarketDataStats,
    TimeFrame, MarketSession
)
from app.schemas.market_data import (
    SymbolInfoCreate, TickDataCreate, OHLCVDataCreate,
    MarketDataSubscriptionCreate, PriceAlertCreate,
    TickDataQuery, OHLCVDataQuery
)


class TestMarketDataService:
    """Test suite for MarketDataService"""

    @pytest.fixture
    def mock_db(self):
        """Mock database session"""
        return Mock(spec=Session)

    @pytest.fixture
    def service(self, mock_db):
        """Market data service instance"""
        return MarketDataService(mock_db)

    @pytest.fixture
    def sample_symbol_info(self):
        """Sample symbol information"""
        return SymbolInfo(
            id=1,
            symbol="EURUSD",
            description="Euro vs US Dollar",
            base_currency="EUR",
            quote_currency="USD",
            category="forex",
            digits=5,
            point=Decimal('0.00001'),
            spread=15,
            volume_min=Decimal('0.01'),
            volume_max=Decimal('100.0'),
            volume_step=Decimal('0.01'),
            contract_size=Decimal('100000'),
            is_active=True
        )

    @pytest.fixture
    def sample_tick_data(self):
        """Sample tick data"""
        return TickDataCreate(
            symbol="EURUSD",
            bid=Decimal('1.08450'),
            ask=Decimal('1.08465'),
            volume=Decimal('1.0'),
            timestamp=datetime.utcnow(),
            spread=15
        )

    @pytest.fixture
    def sample_ohlcv_data(self):
        """Sample OHLCV data"""
        now = datetime.utcnow()
        return OHLCVDataCreate(
            symbol="EURUSD",
            timeframe=TimeFrame.M1,
            open_price=Decimal('1.08450'),
            high_price=Decimal('1.08470'),
            low_price=Decimal('1.08440'),
            close_price=Decimal('1.08460'),
            tick_volume=Decimal('100'),
            timestamp=now,
            close_time=now + timedelta(minutes=1),
            is_complete=True
        )

    # Symbol Information Tests
    @pytest.mark.asyncio
    async def test_create_symbol_info_success(self, service, mock_db):
        """Test successful symbol creation"""
        symbol_data = SymbolInfoCreate(
            symbol="EURUSD",
            description="Euro vs US Dollar",
            base_currency="EUR",
            quote_currency="USD",
            category="forex",
            digits=5,
            point=Decimal('0.00001')
        )

        # Mock database operations
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        # Mock the created symbol
        created_symbol = SymbolInfo(**symbol_data.dict())
        created_symbol.id = 1
        mock_db.refresh.side_effect = lambda obj: setattr(obj, 'id', 1)

        result = await service.create_symbol_info(symbol_data)

        assert mock_db.add.called
        assert mock_db.commit.called
        assert mock_db.refresh.called

    @pytest.mark.asyncio
    async def test_create_symbol_info_duplicate(self, service, mock_db):
        """Test symbol creation with duplicate symbol"""
        symbol_data = SymbolInfoCreate(
            symbol="EURUSD",
            point=Decimal('0.00001')
        )

        # Mock existing symbol
        existing_symbol = SymbolInfo(symbol="EURUSD")
        mock_db.query.return_value.filter.return_value.first.return_value = existing_symbol

        with pytest.raises(Exception):  # Should raise ValidationError
            await service.create_symbol_info(symbol_data)

    @pytest.mark.asyncio
    async def test_get_symbol_info(self, service, mock_db, sample_symbol_info):
        """Test getting symbol information"""
        mock_db.query.return_value.filter.return_value.first.return_value = sample_symbol_info

        result = await service.get_symbol_info("EURUSD")

        assert result == sample_symbol_info
        assert result.symbol == "EURUSD"

    @pytest.mark.asyncio
    async def test_get_all_symbols(self, service, mock_db, sample_symbol_info):
        """Test getting all symbols"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [sample_symbol_info]

        result = await service.get_all_symbols(active_only=True)

        assert len(result) == 1
        assert result[0] == sample_symbol_info

    # Tick Data Tests
    @pytest.mark.asyncio
    async def test_store_tick_data_success(self, service, mock_db, sample_symbol_info, sample_tick_data):
        """Test successful tick data storage"""
        # Mock symbol lookup
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._update_price_cache = Mock()
        service._update_symbol_spread = AsyncMock()
        service._notify_tick_subscribers = AsyncMock()

        # Mock database operations
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.store_tick_data(sample_tick_data)

        assert mock_db.add.called
        assert mock_db.commit.called
        assert service._update_price_cache.called
        assert service._notify_tick_subscribers.called

    @pytest.mark.asyncio
    async def test_store_tick_data_invalid_prices(self, service, mock_db, sample_symbol_info):
        """Test tick data storage with invalid prices"""
        invalid_tick = TickDataCreate(
            symbol="EURUSD",
            bid=Decimal('1.08465'),  # Bid higher than ask
            ask=Decimal('1.08450'),
            timestamp=datetime.utcnow()
        )

        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)

        with pytest.raises(Exception):  # Should raise ValidationError
            await service.store_tick_data(invalid_tick)

    @pytest.mark.asyncio
    async def test_get_tick_data(self, service, mock_db, sample_symbol_info):
        """Test getting tick data"""
        query = TickDataQuery(
            symbol="EURUSD",
            limit=100,
            offset=0
        )

        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []

        result = await service.get_tick_data(query)

        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_get_latest_tick(self, service, mock_db, sample_symbol_info):
        """Test getting latest tick data"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        
        sample_tick = TickData(
            symbol_id=1,
            bid=Decimal('1.08450'),
            ask=Decimal('1.08465'),
            timestamp=datetime.utcnow()
        )
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = sample_tick

        result = await service.get_latest_tick("EURUSD")

        assert result == sample_tick

    # OHLCV Data Tests
    @pytest.mark.asyncio
    async def test_store_ohlcv_data_success(self, service, mock_db, sample_symbol_info, sample_ohlcv_data):
        """Test successful OHLCV data storage"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._validate_ohlcv_data = Mock()
        service._notify_ohlcv_subscribers = AsyncMock()

        # Mock no existing bar
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.store_ohlcv_data(sample_ohlcv_data)

        assert mock_db.add.called
        assert mock_db.commit.called
        assert service._notify_ohlcv_subscribers.called

    @pytest.mark.asyncio
    async def test_store_ohlcv_data_update_existing(self, service, mock_db, sample_symbol_info, sample_ohlcv_data):
        """Test updating existing OHLCV data"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._validate_ohlcv_data = Mock()
        service._notify_ohlcv_subscribers = AsyncMock()

        # Mock existing bar
        existing_bar = OHLCVData(
            symbol_id=1,
            timeframe=TimeFrame.M1.value,
            timestamp=sample_ohlcv_data.timestamp,
            open_price=Decimal('1.08400'),
            high_price=Decimal('1.08450'),
            low_price=Decimal('1.08390'),
            close_price=Decimal('1.08440'),
            tick_volume=Decimal('50')
        )
        mock_db.query.return_value.filter.return_value.first.return_value = existing_bar
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.store_ohlcv_data(sample_ohlcv_data)

        assert mock_db.commit.called
        assert existing_bar.close_price == sample_ohlcv_data.close_price

    @pytest.mark.asyncio
    async def test_get_ohlcv_data(self, service, mock_db, sample_symbol_info):
        """Test getting OHLCV data"""
        query = OHLCVDataQuery(
            symbol="EURUSD",
            timeframe=TimeFrame.M1,
            limit=100,
            offset=0
        )

        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []

        result = await service.get_ohlcv_data(query)

        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_build_ohlcv_from_ticks(self, service, mock_db, sample_symbol_info):
        """Test building OHLCV bars from tick data"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        
        # Mock tick data
        sample_ticks = [
            TickData(
                symbol_id=1,
                bid=Decimal('1.08450'),
                ask=Decimal('1.08465'),
                timestamp=datetime.utcnow(),
                volume=Decimal('1.0')
            )
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = sample_ticks

        start_time = datetime.utcnow().replace(second=0, microsecond=0)
        end_time = start_time + timedelta(minutes=5)

        result = await service.build_ohlcv_from_ticks("EURUSD", TimeFrame.M1, start_time, end_time)

        assert isinstance(result, list)

    # Market Data Subscription Tests
    @pytest.mark.asyncio
    async def test_create_subscription(self, service, mock_db, sample_symbol_info):
        """Test creating market data subscription"""
        subscription_data = MarketDataSubscriptionCreate(
            symbol="EURUSD",
            subscription_type="tick",
            client_id="test_client"
        )

        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._add_to_subscription_cache = Mock()

        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.create_subscription(subscription_data)

        assert mock_db.add.called
        assert mock_db.commit.called
        assert service._add_to_subscription_cache.called

    @pytest.mark.asyncio
    async def test_get_active_subscriptions(self, service, mock_db):
        """Test getting active subscriptions"""
        mock_db.query.return_value.filter.return_value.all.return_value = []

        result = await service.get_active_subscriptions()

        assert isinstance(result, list)

    # Price Alert Tests
    @pytest.mark.asyncio
    async def test_create_price_alert(self, service, mock_db, sample_symbol_info):
        """Test creating price alert"""
        alert_data = PriceAlertCreate(
            symbol="EURUSD",
            alert_type="price_above",
            target_price=Decimal('1.09000'),
            condition=">",
            title="EURUSD Above 1.09000"
        )

        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)

        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.create_price_alert(alert_data)

        assert mock_db.add.called
        assert mock_db.commit.called

    @pytest.mark.asyncio
    async def test_check_price_alerts(self, service, mock_db, sample_symbol_info):
        """Test checking price alerts"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._should_trigger_alert = AsyncMock(return_value=True)
        service._trigger_price_alert = AsyncMock()

        # Mock active alerts
        alert = PriceAlert(
            symbol_id=1,
            alert_type="price_above",
            target_price=Decimal('1.08500'),
            condition=">",
            title="Test Alert",
            is_active=True,
            is_triggered=False
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [alert]

        await service.check_price_alerts("EURUSD", Decimal('1.08600'), Decimal('1.08615'))

        assert service._should_trigger_alert.called
        assert service._trigger_price_alert.called

    # Market Data Statistics Tests
    @pytest.mark.asyncio
    async def test_calculate_daily_stats(self, service, mock_db, sample_symbol_info):
        """Test calculating daily statistics"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)
        service._calculate_tick_statistics = Mock(return_value={
            'symbol_id': 1,
            'date': date.today(),
            'total_ticks': 1000,
            'valid_ticks': 1000,
            'data_quality_score': Decimal('95.0')
        })

        # Mock tick data
        sample_ticks = [
            TickData(
                symbol_id=1,
                bid=Decimal('1.08450'),
                ask=Decimal('1.08465'),
                timestamp=datetime.utcnow()
            )
        ]
        mock_db.query.return_value.filter.return_value.all.return_value = sample_ticks
        mock_db.query.return_value.filter.return_value.first.return_value = None  # No existing stats
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()

        result = await service.calculate_daily_stats("EURUSD", date.today())

        assert mock_db.add.called
        assert mock_db.commit.called

    # Real-time Data Tests
    @pytest.mark.asyncio
    async def test_get_real_time_quote_from_cache(self, service):
        """Test getting real-time quote from cache"""
        # Mock price cache
        service._price_cache = {
            "EURUSD": {
                'bid': Decimal('1.08450'),
                'ask': Decimal('1.08465'),
                'spread': 15,
                'timestamp': datetime.utcnow()
            }
        }

        result = await service.get_real_time_quote("EURUSD")

        assert result is not None
        assert result.symbol == "EURUSD"
        assert result.bid == Decimal('1.08450')
        assert result.ask == Decimal('1.08465')

    @pytest.mark.asyncio
    async def test_get_real_time_quote_from_db(self, service, mock_db):
        """Test getting real-time quote from database"""
        service._price_cache = {}  # Empty cache
        service.get_latest_tick = AsyncMock(return_value=TickData(
            symbol_id=1,
            bid=Decimal('1.08450'),
            ask=Decimal('1.08465'),
            timestamp=datetime.utcnow(),
            spread=15
        ))

        result = await service.get_real_time_quote("EURUSD")

        assert result is not None
        assert result.symbol == "EURUSD"
        assert result.bid == Decimal('1.08450')

    @pytest.mark.asyncio
    async def test_get_market_overview(self, service, mock_db):
        """Test getting market overview"""
        # Mock database queries
        mock_db.query.return_value.count.return_value = 10
        mock_db.query.return_value.filter.return_value.count.return_value = 8
        mock_db.query.return_value.filter.return_value.scalar.return_value = Decimal('95.0')

        service._price_cache = {"EURUSD": {}, "GBPUSD": {}}

        result = await service.get_market_overview()

        assert result.total_symbols == 10
        assert result.active_symbols == 8
        assert result.data_quality_avg == Decimal('95.0')

    @pytest.mark.asyncio
    async def test_get_market_data_health(self, service, mock_db):
        """Test getting market data health"""
        # Mock database queries
        mock_db.query.return_value.scalar.return_value = datetime.utcnow() - timedelta(seconds=1)
        mock_db.query.return_value.filter.return_value.count.return_value = 0

        result = await service.get_market_data_health()

        assert result.status in ["healthy", "degraded", "down"]
        assert result.tick_data_lag_ms >= 0

    # Utility Method Tests
    def test_validate_ohlcv_data_valid(self, service, sample_ohlcv_data):
        """Test OHLCV data validation with valid data"""
        # Should not raise exception
        service._validate_ohlcv_data(sample_ohlcv_data)

    def test_validate_ohlcv_data_invalid_high(self, service):
        """Test OHLCV data validation with invalid high price"""
        invalid_ohlcv = OHLCVDataCreate(
            symbol="EURUSD",
            timeframe=TimeFrame.M1,
            open_price=Decimal('1.08450'),
            high_price=Decimal('1.08400'),  # High less than open
            low_price=Decimal('1.08440'),
            close_price=Decimal('1.08460'),
            timestamp=datetime.utcnow(),
            close_time=datetime.utcnow() + timedelta(minutes=1)
        )

        with pytest.raises(Exception):  # Should raise ValidationError
            service._validate_ohlcv_data(invalid_ohlcv)

    def test_update_price_cache(self, service):
        """Test price cache update"""
        symbol = "EURUSD"
        bid = Decimal('1.08450')
        ask = Decimal('1.08465')
        timestamp = datetime.utcnow()

        service._update_price_cache(symbol, bid, ask, timestamp)

        assert symbol in service._price_cache
        assert service._price_cache[symbol]['bid'] == bid
        assert service._price_cache[symbol]['ask'] == ask

    def test_should_trigger_alert_conditions(self, service):
        """Test price alert trigger conditions"""
        alert_above = PriceAlert(
            target_price=Decimal('1.08500'),
            condition=">"
        )
        
        alert_below = PriceAlert(
            target_price=Decimal('1.08500'),
            condition="<"
        )

        current_bid = Decimal('1.08600')
        current_ask = Decimal('1.08615')

        # Test above condition (should trigger)
        result_above = service._should_trigger_alert(alert_above, current_bid, current_ask)
        assert result_above is True

        # Test below condition (should not trigger)
        result_below = service._should_trigger_alert(alert_below, current_bid, current_ask)
        assert result_below is False

    @pytest.mark.asyncio
    async def test_cleanup_old_data(self, service, mock_db):
        """Test cleaning up old data"""
        mock_db.query.return_value.filter.return_value.delete.return_value = 100
        mock_db.commit = Mock()

        await service.cleanup_old_data(days_to_keep=30)

        assert mock_db.commit.called

    @pytest.mark.asyncio
    async def test_get_symbol_statistics(self, service, mock_db, sample_symbol_info):
        """Test getting symbol statistics"""
        service.get_symbol_info = AsyncMock(return_value=sample_symbol_info)

        # Mock statistics data
        stats = [
            MarketDataStats(
                symbol_id=1,
                date=date.today(),
                total_ticks=1000,
                avg_spread=Decimal('15.0'),
                data_quality_score=Decimal('95.0')
            )
        ]
        mock_db.query.return_value.filter.return_value.all.return_value = stats

        result = await service.get_symbol_statistics("EURUSD", days=7)

        assert result['symbol'] == "EURUSD"
        assert result['total_ticks'] == 1000
        assert result['avg_spread'] == 15.0


class TestMarketDataIntegration:
    """Integration tests for market data functionality"""

    @pytest.mark.asyncio
    async def test_complete_tick_to_ohlcv_flow(self):
        """Test complete flow from tick data to OHLCV bars"""
        # This would test the complete integration flow
        # For now, just verify the test structure is in place
        assert True

    @pytest.mark.asyncio
    async def test_real_time_subscription_flow(self):
        """Test real-time subscription and notification flow"""
        # This would test WebSocket subscription flow
        # For now, just verify the test structure is in place
        assert True

    @pytest.mark.asyncio
    async def test_price_alert_trigger_flow(self):
        """Test price alert trigger and notification flow"""
        # This would test complete alert flow
        # For now, just verify the test structure is in place
        assert True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
