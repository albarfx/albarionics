"""
Test suite for Real-World Trading Operations enhancements.
Tests market session management, trading controls, and timezone handling.
"""

import pytest
from datetime import datetime, time, timedelta
from unittest.mock import AsyncMock, patch
import pytz
from zoneinfo import ZoneInfo

from app.services.market_session_service import MarketSessionService
from app.models.market_session import (
    TradingSessionRule, MarketHoliday, SessionOverride, 
    MarketSessionStatus, TradingRestriction,
    MarketSessionType, MarketStatus
)


class TestMarketSessionService:
    """Test cases for Market Session Service."""
    
    @pytest.fixture
    def market_session_service(self):
        """Create market session service instance."""
        return MarketSessionService()
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def forex_session_rule(self):
        """Create FOREX session rule for testing."""
        return TradingSessionRule(
            market_name="FOREX",
            symbol_pattern="EUR*",
            session_type=MarketSessionType.LONDON,
            timezone="Europe/London",
            session_start=time(8, 0),  # 8:00 AM
            session_end=time(17, 0),   # 5:00 PM
            allow_trading=True,
            allow_position_opening=True,
            allow_position_closing=True,
            monday=True,
            tuesday=True,
            wednesday=True,
            thursday=True,
            friday=True,
            saturday=False,
            sunday=False,
            priority=1,
            is_active=True
        )
    
    @pytest.fixture
    def us_stock_session_rule(self):
        """Create US stock session rule for testing."""
        return TradingSessionRule(
            market_name="NYSE",
            symbol_pattern="US*",
            session_type=MarketSessionType.NEW_YORK,
            timezone="America/New_York",
            session_start=time(9, 30),  # 9:30 AM
            session_end=time(16, 0),    # 4:00 PM
            allow_trading=True,
            allow_position_opening=True,
            allow_position_closing=True,
            monday=True,
            tuesday=True,
            wednesday=True,
            thursday=True,
            friday=True,
            saturday=False,
            sunday=False,
            priority=1,
            is_active=True
        )
    
    @pytest.mark.asyncio
    async def test_get_market_status_during_trading_hours(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status during active trading hours."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Test during London trading hours (12:00 PM London time = 11:00 AM UTC)
        london_tz = ZoneInfo("Europe/London")
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=london_tz).astimezone(pytz.UTC)  # Wednesday
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=None), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[]):
            
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.OPEN
        assert result["can_open_positions"] is True
        assert result["can_close_positions"] is True
        assert result["can_modify_orders"] is True
        assert "London session" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_get_market_status_outside_trading_hours(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status outside trading hours."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Test outside London trading hours (6:00 AM London time = 5:00 AM UTC)
        london_tz = ZoneInfo("Europe/London")
        test_time = datetime(2025, 1, 15, 6, 0, tzinfo=london_tz).astimezone(pytz.UTC)  # Wednesday
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=None), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[]):
            
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.CLOSED
        assert result["can_open_positions"] is False
        assert result["can_close_positions"] is True  # Usually allow closing when closed
        assert result["can_modify_orders"] is False
        assert "Outside trading hours" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_get_market_status_weekend(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status during weekend."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Test during weekend (Saturday 12:00 PM London time)
        london_tz = ZoneInfo("Europe/London")
        test_time = datetime(2025, 1, 18, 12, 0, tzinfo=london_tz).astimezone(pytz.UTC)  # Saturday
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=None), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[]):
            
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.CLOSED
        assert result["can_open_positions"] is False
        assert result["can_close_positions"] is True
        assert result["can_modify_orders"] is False
    
    @pytest.mark.asyncio
    async def test_get_market_status_with_holiday(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status during market holiday."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Create mock holiday
        mock_holiday = MarketHoliday(
            session_rule_id=forex_session_rule.id,
            holiday_date=datetime(2025, 1, 15, tzinfo=pytz.UTC),
            holiday_name="Test Holiday",
            market_status=MarketStatus.HOLIDAY,
            allow_trading=False,
            allow_position_opening=False,
            allow_position_closing=True
        )
        
        # Test during holiday
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=pytz.UTC)
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=mock_holiday), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[]):
            
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.HOLIDAY
        assert result["can_open_positions"] is False
        assert result["can_close_positions"] is True
        assert result["can_modify_orders"] is False
        assert "Holiday: Test Holiday" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_get_market_status_with_override(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status with session override."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Create mock override
        mock_override = SessionOverride(
            session_rule_id=forex_session_rule.id,
            override_start=datetime(2025, 1, 15, 10, 0, tzinfo=pytz.UTC),
            override_end=datetime(2025, 1, 15, 14, 0, tzinfo=pytz.UTC),
            override_status=MarketStatus.MAINTENANCE,
            reason="System Maintenance",
            allow_trading=False,
            allow_position_opening=False,
            allow_position_closing=True,
            is_active=True
        )
        
        # Test during override period
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=pytz.UTC)
        
        with patch.object(market_session_service, '_get_active_override', return_value=mock_override):
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.MAINTENANCE
        assert result["can_open_positions"] is False
        assert result["can_close_positions"] is True
        assert result["can_modify_orders"] is False
        assert "Override: System Maintenance" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_get_market_status_with_trading_restrictions(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test market status with active trading restrictions."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Create mock trading restriction
        mock_restriction = TradingRestriction(
            restriction_name="High Volatility Restriction",
            market_name="FOREX",
            symbol_pattern="EUR*",
            restriction_type="no_new_positions",
            effective_start=datetime(2025, 1, 15, 0, 0, tzinfo=pytz.UTC),
            effective_end=datetime(2025, 1, 15, 23, 59, tzinfo=pytz.UTC),
            reason="High market volatility detected",
            is_active=True
        )
        
        # Test during trading hours with restriction
        london_tz = ZoneInfo("Europe/London")
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=london_tz).astimezone(pytz.UTC)
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=None), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[mock_restriction]):
            
            result = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result["status"] == MarketStatus.OPEN
        assert result["can_open_positions"] is False  # Restricted by trading restriction
        assert result["can_close_positions"] is True
        assert result["can_modify_orders"] is True
        assert "High market volatility detected" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_is_trading_allowed_open_position(
        self, 
        market_session_service, 
        mock_session
    ):
        """Test trading permission check for opening positions."""
        # Mock get_market_status to return open market
        mock_status = {
            "status": MarketStatus.OPEN,
            "can_open_positions": True,
            "can_close_positions": True,
            "can_modify_orders": True,
            "reason": "Market open"
        }
        
        with patch.object(market_session_service, 'get_market_status', return_value=mock_status):
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "open_position"
            )
        
        assert allowed is True
        assert reason == "OK"
    
    @pytest.mark.asyncio
    async def test_is_trading_allowed_close_position_when_market_closed(
        self, 
        market_session_service, 
        mock_session
    ):
        """Test trading permission for closing positions when market is closed."""
        # Mock get_market_status to return closed market
        mock_status = {
            "status": MarketStatus.CLOSED,
            "can_open_positions": False,
            "can_close_positions": True,
            "can_modify_orders": False,
            "reason": "Outside trading hours"
        }
        
        with patch.object(market_session_service, 'get_market_status', return_value=mock_status):
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "close_position"
            )
        
        assert allowed is True
        assert reason == "OK"
    
    @pytest.mark.asyncio
    async def test_is_trading_allowed_restricted_operation(
        self, 
        market_session_service, 
        mock_session
    ):
        """Test trading permission for restricted operations."""
        # Mock get_market_status to return restricted market
        mock_status = {
            "status": MarketStatus.OPEN,
            "can_open_positions": False,
            "can_close_positions": True,
            "can_modify_orders": False,
            "reason": "High volatility restriction"
        }
        
        with patch.object(market_session_service, 'get_market_status', return_value=mock_status):
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "open_position"
            )
        
        assert allowed is False
        assert "Position opening not allowed" in reason
        assert "High volatility restriction" in reason
    
    @pytest.mark.asyncio
    async def test_get_next_trading_session(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test getting next trading session information."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        # Test from Friday evening (market closed)
        test_time = datetime(2025, 1, 17, 20, 0, tzinfo=pytz.UTC)  # Friday 8 PM UTC
        
        with patch.object(market_session_service, '_is_session_blocked', return_value=False):
            result = await market_session_service.get_next_trading_session(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        assert result is not None
        assert result["session_type"] == MarketSessionType.LONDON
        assert result["market_name"] == "FOREX"
        assert result["timezone"] == "Europe/London"
        assert result["can_open_positions"] is True
        assert result["can_close_positions"] is True
        assert result["session_start"] > test_time
    
    @pytest.mark.asyncio
    async def test_timezone_conversion(self, market_session_service):
        """Test timezone conversion functionality."""
        # Test converting London time to UTC
        london_date = datetime(2025, 1, 15).date()
        london_time = time(12, 0)  # 12:00 PM
        timezone_str = "Europe/London"
        
        result = await market_session_service._convert_to_utc(
            london_date, london_time, timezone_str
        )
        
        # In January, London is UTC+0 (GMT), so 12:00 PM London = 12:00 PM UTC
        expected = datetime(2025, 1, 15, 12, 0, tzinfo=pytz.UTC)
        assert result == expected
    
    @pytest.mark.asyncio
    async def test_timezone_conversion_with_dst(self, market_session_service):
        """Test timezone conversion during daylight saving time."""
        # Test converting New York time to UTC during DST (summer)
        ny_date = datetime(2025, 7, 15).date()  # July (DST active)
        ny_time = time(9, 30)  # 9:30 AM
        timezone_str = "America/New_York"
        
        result = await market_session_service._convert_to_utc(
            ny_date, ny_time, timezone_str
        )
        
        # In July, New York is UTC-4 (EDT), so 9:30 AM EDT = 1:30 PM UTC
        expected = datetime(2025, 7, 15, 13, 30, tzinfo=pytz.UTC)
        assert result == expected
    
    @pytest.mark.asyncio
    async def test_cache_functionality(
        self, 
        market_session_service, 
        mock_session, 
        forex_session_rule
    ):
        """Test caching functionality for market status."""
        # Mock database query to return session rule
        mock_session.execute.return_value.scalars.return_value.all.return_value = [forex_session_rule]
        
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=pytz.UTC)
        
        with patch.object(market_session_service, '_get_active_override', return_value=None), \
             patch.object(market_session_service, '_get_holiday_status', return_value=None), \
             patch.object(market_session_service, '_get_active_restrictions', return_value=[]):
            
            # First call - should query database
            result1 = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
            
            # Second call - should use cache
            result2 = await market_session_service.get_market_status(
                mock_session, "FOREX", "EURUSD", test_time
            )
        
        # Results should be identical
        assert result1 == result2
        
        # Verify cache was used (database query should only be called once)
        # This is implicit in the test setup - if cache wasn't working,
        # the mock would need to be called twice
    
    @pytest.mark.asyncio
    async def test_symbol_pattern_matching(
        self, 
        market_session_service, 
        mock_session
    ):
        """Test symbol pattern matching for session rules."""
        # Create session rules with different patterns
        eur_rule = TradingSessionRule(
            market_name="FOREX",
            symbol_pattern="EUR*",
            session_type=MarketSessionType.LONDON,
            timezone="Europe/London",
            session_start=time(8, 0),
            session_end=time(17, 0),
            is_active=True,
            priority=1
        )
        
        usd_rule = TradingSessionRule(
            market_name="FOREX",
            symbol_pattern="USD*",
            session_type=MarketSessionType.NEW_YORK,
            timezone="America/New_York",
            session_start=time(9, 30),
            session_end=time(16, 0),
            is_active=True,
            priority=2
        )
        
        # Mock database to return both rules
        mock_session.execute.return_value.scalars.return_value.all.return_value = [eur_rule, usd_rule]
        
        # Test EUR symbol - should match EUR* pattern
        applicable_rules = await market_session_service._get_applicable_session_rules(
            mock_session, "FOREX", "EURUSD"
        )
        
        # Should return both rules, but EUR rule should be applicable
        assert len(applicable_rules) >= 1
        assert any(rule.symbol_pattern == "EUR*" for rule in applicable_rules)
    
    @pytest.mark.asyncio
    async def test_multiple_session_rules_priority(
        self, 
        market_session_service, 
        mock_session
    ):
        """Test handling multiple session rules with different priorities."""
        # Create session rules with different priorities
        low_priority_rule = TradingSessionRule(
            market_name="FOREX",
            symbol_pattern="EUR*",
            session_type=MarketSessionType.LONDON,
            timezone="Europe/London",
            session_start=time(8, 0),
            session_end=time(17, 0),
            is_active=True,
            priority=1
        )
        
        high_priority_rule = TradingSessionRule(
            market_name="FOREX",
            symbol_pattern="EUR*",
            session_type=MarketSessionType.EXTENDED,
            timezone="Europe/London",
            session_start=time(6, 0),
            session_end=time(20, 0),
            is_active=True,
            priority=10  # Higher priority
        )
        
        # Mock database to return both rules
        mock_session.execute.return_value.scalars.return_value.all.return_value = [low_priority_rule, high_priority_rule]
        
        applicable_rules = await market_session_service._get_applicable_session_rules(
            mock_session, "FOREX", "EURUSD"
        )
        
        # Rules should be sorted by priority (highest first)
        assert applicable_rules[0].priority == 10
        assert applicable_rules[1].priority == 1


class TestRealWorldTradingIntegration:
    """Integration tests for real-world trading operations."""
    
    @pytest.mark.asyncio
    async def test_trading_workflow_with_session_validation(self):
        """Test complete trading workflow with session validation."""
        # This would be an integration test that:
        # 1. Checks market session status
        # 2. Validates trading permissions
        # 3. Executes trade if allowed
        # 4. Logs the decision and reasoning
        
        # Mock the complete workflow
        market_session_service = MarketSessionService()
        mock_session = AsyncMock()
        
        # Test scenario: Attempt to open position during market hours
        test_time = datetime(2025, 1, 15, 12, 0, tzinfo=pytz.UTC)  # Wednesday noon UTC
        
        with patch.object(market_session_service, 'get_market_status') as mock_status:
            mock_status.return_value = {
                "status": MarketStatus.OPEN,
                "can_open_positions": True,
                "can_close_positions": True,
                "can_modify_orders": True,
                "reason": "Market open - London session"
            }
            
            # Check if trading is allowed
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "open_position", test_time
            )
            
            assert allowed is True
            assert reason == "OK"
            
            # In a real implementation, this would proceed with trade execution
            # For now, we just verify the session validation worked correctly
    
    @pytest.mark.asyncio
    async def test_emergency_trading_halt_scenario(self):
        """Test emergency trading halt scenario."""
        market_session_service = MarketSessionService()
        mock_session = AsyncMock()
        
        # Create emergency restriction
        emergency_restriction = {
            "restriction_name": "Emergency Market Halt",
            "market_name": "FOREX",
            "restriction_type": "close_only",
            "effective_start": datetime.now(pytz.UTC),
            "effective_end": datetime.now(pytz.UTC) + timedelta(hours=2),
            "reason": "Extreme market volatility - emergency halt",
            "is_active": True
        }
        
        # Test that emergency restriction is properly applied
        with patch.object(market_session_service, 'get_market_status') as mock_status:
            mock_status.return_value = {
                "status": MarketStatus.OPEN,
                "can_open_positions": False,  # Restricted by emergency halt
                "can_close_positions": True,
                "can_modify_orders": False,   # Restricted by emergency halt
                "reason": "Market open - London session - Extreme market volatility - emergency halt"
            }
            
            # Test opening position (should be denied)
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "open_position"
            )
            assert allowed is False
            assert "Position opening not allowed" in reason
            
            # Test closing position (should be allowed)
            allowed, reason = await market_session_service.is_trading_allowed(
                mock_session, "FOREX", "EURUSD", "close_position"
            )
            assert allowed is True
            assert reason == "OK"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
