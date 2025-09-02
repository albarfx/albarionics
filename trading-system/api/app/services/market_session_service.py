"""
Market Session Service for Real-World Trading Operations.
Provides timezone-aware market session management and trading controls.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from datetime import datetime, time, timedelta
from typing import List, Optional, Dict, Any, Tuple
import pytz
from zoneinfo import ZoneInfo
import fnmatch
import logging

from app.models.market_session import (
    TradingSessionRule, MarketHoliday, SessionOverride, 
    MarketSessionStatus, TradingRestriction,
    MarketSessionType, MarketStatus
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class MarketSessionService(BaseService):
    """Service for managing market sessions and trading hours."""
    
    def __init__(self):
        super().__init__()
        self._session_cache = {}
        self._cache_expiry = {}
        self._cache_duration = 300  # 5 minutes cache
    
    async def get_market_status(
        self, 
        session: AsyncSession, 
        market_name: str, 
        symbol: Optional[str] = None,
        check_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get current market status for a market/symbol.
        
        Args:
            session: Database session
            market_name: Market name (e.g., "FOREX", "NYSE")
            symbol: Optional specific symbol
            check_time: Time to check (defaults to now)
            
        Returns:
            Dict with market status information
        """
        if check_time is None:
            check_time = datetime.now(pytz.UTC)
        
        try:
            # Check cache first
            cache_key = f"{market_name}_{symbol}_{int(check_time.timestamp() // 60)}"
            if cache_key in self._session_cache:
                if datetime.now().timestamp() < self._cache_expiry.get(cache_key, 0):
                    return self._session_cache[cache_key]
            
            # Get applicable session rules
            session_rules = await self._get_applicable_session_rules(
                session, market_name, symbol
            )
            
            if not session_rules:
                return {
                    "status": MarketStatus.CLOSED,
                    "reason": "No session rules found",
                    "can_open_positions": False,
                    "can_close_positions": True,
                    "can_modify_orders": False,
                    "next_session_start": None,
                    "current_session_end": None
                }
            
            # Check for overrides first
            override = await self._get_active_override(session, session_rules, check_time)
            if override:
                result = await self._process_session_override(override, check_time)
                self._cache_result(cache_key, result)
                return result
            
            # Check for holidays
            holiday = await self._get_holiday_status(session, session_rules, check_time)
            if holiday:
                result = await self._process_holiday_status(holiday, check_time)
                self._cache_result(cache_key, result)
                return result
            
            # Process normal session rules
            result = await self._process_session_rules(session_rules, check_time)
            
            # Apply any active trading restrictions
            restrictions = await self._get_active_restrictions(
                session, market_name, symbol, check_time
            )
            if restrictions:
                result = await self._apply_trading_restrictions(result, restrictions)
            
            self._cache_result(cache_key, result)
            return result
            
        except Exception as e:
            logger.error(f"Error getting market status: {str(e)}")
            return {
                "status": MarketStatus.CLOSED,
                "reason": f"Error: {str(e)}",
                "can_open_positions": False,
                "can_close_positions": True,
                "can_modify_orders": False,
                "next_session_start": None,
                "current_session_end": None
            }
    
    async def is_trading_allowed(
        self,
        session: AsyncSession,
        market_name: str,
        symbol: str,
        operation_type: str = "open_position",
        check_time: Optional[datetime] = None
    ) -> Tuple[bool, str]:
        """
        Check if a specific trading operation is allowed.
        
        Args:
            session: Database session
            market_name: Market name
            symbol: Trading symbol
            operation_type: Type of operation ("open_position", "close_position", "modify_order")
            check_time: Time to check (defaults to now)
            
        Returns:
            Tuple of (is_allowed, reason)
        """
        try:
            market_status = await self.get_market_status(
                session, market_name, symbol, check_time
            )
            
            if operation_type == "open_position":
                allowed = market_status.get("can_open_positions", False)
                reason = "Position opening not allowed" if not allowed else "OK"
            elif operation_type == "close_position":
                allowed = market_status.get("can_close_positions", True)
                reason = "Position closing not allowed" if not allowed else "OK"
            elif operation_type == "modify_order":
                allowed = market_status.get("can_modify_orders", False)
                reason = "Order modification not allowed" if not allowed else "OK"
            else:
                allowed = False
                reason = f"Unknown operation type: {operation_type}"
            
            if not allowed and market_status.get("reason"):
                reason = f"{reason} - {market_status['reason']}"
            
            return allowed, reason
            
        except Exception as e:
            logger.error(f"Error checking trading permission: {str(e)}")
            return False, f"Error checking permissions: {str(e)}"
    
    async def get_next_trading_session(
        self,
        session: AsyncSession,
        market_name: str,
        symbol: Optional[str] = None,
        from_time: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get the next trading session information.
        
        Args:
            session: Database session
            market_name: Market name
            symbol: Optional specific symbol
            from_time: Time to search from (defaults to now)
            
        Returns:
            Dict with next session information or None
        """
        if from_time is None:
            from_time = datetime.now(pytz.UTC)
        
        try:
            session_rules = await self._get_applicable_session_rules(
                session, market_name, symbol
            )
            
            if not session_rules:
                return None
            
            # Look ahead up to 7 days
            for days_ahead in range(7):
                check_date = from_time.date() + timedelta(days=days_ahead)
                
                for rule in session_rules:
                    if not await self._is_rule_active_on_date(rule, check_date):
                        continue
                    
                    # Convert session times to UTC
                    session_start_utc = await self._convert_to_utc(
                        check_date, rule.session_start, rule.timezone
                    )
                    
                    if session_start_utc > from_time:
                        # Check if this session is not blocked by holidays/overrides
                        if not await self._is_session_blocked(session, rule, session_start_utc):
                            session_end_utc = await self._convert_to_utc(
                                check_date, rule.session_end, rule.timezone
                            )
                            
                            return {
                                "session_start": session_start_utc,
                                "session_end": session_end_utc,
                                "session_type": rule.session_type,
                                "market_name": rule.market_name,
                                "timezone": rule.timezone,
                                "can_open_positions": rule.allow_position_opening,
                                "can_close_positions": rule.allow_position_closing
                            }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting next trading session: {str(e)}")
            return None
    
    async def create_session_rule(
        self,
        session: AsyncSession,
        rule_data: Dict[str, Any]
    ) -> TradingSessionRule:
        """Create a new trading session rule."""
        try:
            rule = TradingSessionRule(**rule_data)
            session.add(rule)
            await session.flush()
            return rule
            
        except Exception as e:
            logger.error(f"Error creating session rule: {str(e)}")
            raise
    
    async def create_market_holiday(
        self,
        session: AsyncSession,
        holiday_data: Dict[str, Any]
    ) -> MarketHoliday:
        """Create a new market holiday."""
        try:
            holiday = MarketHoliday(**holiday_data)
            session.add(holiday)
            await session.flush()
            return holiday
            
        except Exception as e:
            logger.error(f"Error creating market holiday: {str(e)}")
            raise
    
    async def create_session_override(
        self,
        session: AsyncSession,
        override_data: Dict[str, Any]
    ) -> SessionOverride:
        """Create a new session override."""
        try:
            override = SessionOverride(**override_data)
            session.add(override)
            await session.flush()
            return override
            
        except Exception as e:
            logger.error(f"Error creating session override: {str(e)}")
            raise
    
    async def create_trading_restriction(
        self,
        session: AsyncSession,
        restriction_data: Dict[str, Any]
    ) -> TradingRestriction:
        """Create a new trading restriction."""
        try:
            restriction = TradingRestriction(**restriction_data)
            session.add(restriction)
            await session.flush()
            return restriction
            
        except Exception as e:
            logger.error(f"Error creating trading restriction: {str(e)}")
            raise
    
    async def update_market_session_status(
        self,
        session: AsyncSession,
        market_name: str,
        symbol: Optional[str] = None
    ) -> MarketSessionStatus:
        """Update real-time market session status."""
        try:
            current_time = datetime.now(pytz.UTC)
            market_status = await self.get_market_status(
                session, market_name, symbol, current_time
            )
            
            # Find existing status record
            query = select(MarketSessionStatus).where(
                and_(
                    MarketSessionStatus.market_name == market_name,
                    MarketSessionStatus.symbol == symbol
                )
            )
            result = await session.execute(query)
            status_record = result.scalar_one_or_none()
            
            if status_record:
                # Update existing record
                status_record.current_status = MarketStatus(market_status["status"])
                status_record.can_open_positions = market_status["can_open_positions"]
                status_record.can_close_positions = market_status["can_close_positions"]
                status_record.can_modify_orders = market_status["can_modify_orders"]
                status_record.status_reason = market_status.get("reason")
                status_record.last_status_change = current_time
                status_record.current_session_end = market_status.get("current_session_end")
                status_record.next_session_start = market_status.get("next_session_start")
            else:
                # Create new record
                status_record = MarketSessionStatus(
                    market_name=market_name,
                    symbol=symbol,
                    current_status=MarketStatus(market_status["status"]),
                    can_open_positions=market_status["can_open_positions"],
                    can_close_positions=market_status["can_close_positions"],
                    can_modify_orders=market_status["can_modify_orders"],
                    status_reason=market_status.get("reason"),
                    last_status_change=current_time,
                    current_session_end=market_status.get("current_session_end"),
                    next_session_start=market_status.get("next_session_start")
                )
                session.add(status_record)
            
            await session.flush()
            return status_record
            
        except Exception as e:
            logger.error(f"Error updating market session status: {str(e)}")
            raise
    
    # Private helper methods
    
    async def _get_applicable_session_rules(
        self,
        session: AsyncSession,
        market_name: str,
        symbol: Optional[str] = None
    ) -> List[TradingSessionRule]:
        """Get session rules applicable to market/symbol."""
        query = select(TradingSessionRule).where(
            and_(
                TradingSessionRule.market_name == market_name,
                TradingSessionRule.is_active == True
            )
        )
        
        result = await session.execute(query)
        all_rules = result.scalars().all()
        
        # Filter by symbol pattern if symbol provided
        if symbol:
            applicable_rules = []
            for rule in all_rules:
                if not rule.symbol_pattern or fnmatch.fnmatch(symbol, rule.symbol_pattern):
                    applicable_rules.append(rule)
            return sorted(applicable_rules, key=lambda r: r.priority, reverse=True)
        
        return sorted(all_rules, key=lambda r: r.priority, reverse=True)
    
    async def _get_active_override(
        self,
        session: AsyncSession,
        session_rules: List[TradingSessionRule],
        check_time: datetime
    ) -> Optional[SessionOverride]:
        """Get active session override if any."""
        rule_ids = [rule.id for rule in session_rules]
        
        query = select(SessionOverride).where(
            and_(
                SessionOverride.session_rule_id.in_(rule_ids),
                SessionOverride.is_active == True,
                SessionOverride.override_start <= check_time,
                SessionOverride.override_end >= check_time
            )
        )
        
        result = await session.execute(query)
        return result.scalar_one_or_none()
    
    async def _get_holiday_status(
        self,
        session: AsyncSession,
        session_rules: List[TradingSessionRule],
        check_time: datetime
    ) -> Optional[MarketHoliday]:
        """Get holiday status if applicable."""
        rule_ids = [rule.id for rule in session_rules]
        check_date = check_time.date()
        
        query = select(MarketHoliday).where(
            and_(
                MarketHoliday.session_rule_id.in_(rule_ids),
                func.date(MarketHoliday.holiday_date) == check_date
            )
        )
        
        result = await session.execute(query)
        return result.scalar_one_or_none()
    
    async def _get_active_restrictions(
        self,
        session: AsyncSession,
        market_name: str,
        symbol: Optional[str],
        check_time: datetime
    ) -> List[TradingRestriction]:
        """Get active trading restrictions."""
        query = select(TradingRestriction).where(
            and_(
                TradingRestriction.is_active == True,
                TradingRestriction.effective_start <= check_time,
                or_(
                    TradingRestriction.effective_end.is_(None),
                    TradingRestriction.effective_end >= check_time
                )
            )
        )
        
        result = await session.execute(query)
        all_restrictions = result.scalars().all()
        
        # Filter applicable restrictions
        applicable = []
        for restriction in all_restrictions:
            if restriction.market_name and restriction.market_name != market_name:
                continue
            if (restriction.symbol_pattern and symbol and 
                not fnmatch.fnmatch(symbol, restriction.symbol_pattern)):
                continue
            applicable.append(restriction)
        
        return applicable
    
    async def _process_session_rules(
        self,
        session_rules: List[TradingSessionRule],
        check_time: datetime
    ) -> Dict[str, Any]:
        """Process normal session rules to determine status."""
        current_utc = check_time
        
        for rule in session_rules:
            # Check if rule applies to current day of week
            weekday = current_utc.weekday()  # 0=Monday, 6=Sunday
            day_attrs = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
            
            if not getattr(rule, day_attrs[weekday]):
                continue
            
            # Convert session times to UTC for comparison
            market_tz = ZoneInfo(rule.timezone)
            current_local = current_utc.astimezone(market_tz)
            current_time = current_local.time()
            
            # Check if within session hours
            if rule.session_start <= current_time <= rule.session_end:
                # Market is open
                next_session = await self._calculate_next_session(rule, current_utc)
                session_end_utc = await self._convert_to_utc(
                    current_local.date(), rule.session_end, rule.timezone
                )
                
                return {
                    "status": MarketStatus.OPEN,
                    "session_type": rule.session_type,
                    "reason": f"Market open - {rule.session_type.value} session",
                    "can_open_positions": rule.allow_position_opening,
                    "can_close_positions": rule.allow_position_closing,
                    "can_modify_orders": rule.allow_trading,
                    "current_session_end": session_end_utc,
                    "next_session_start": next_session
                }
        
        # Market is closed - find next session
        next_session = None
        for rule in session_rules:
            next_session = await self._calculate_next_session(rule, current_utc)
            if next_session:
                break
        
        return {
            "status": MarketStatus.CLOSED,
            "reason": "Outside trading hours",
            "can_open_positions": False,
            "can_close_positions": True,  # Usually allow closing when closed
            "can_modify_orders": False,
            "current_session_end": None,
            "next_session_start": next_session
        }
    
    async def _convert_to_utc(
        self,
        date: datetime.date,
        time_obj: time,
        timezone_str: str
    ) -> datetime:
        """Convert local time to UTC."""
        local_tz = ZoneInfo(timezone_str)
        local_dt = datetime.combine(date, time_obj, tzinfo=local_tz)
        return local_dt.astimezone(pytz.UTC)
    
    async def _calculate_next_session(
        self,
        rule: TradingSessionRule,
        from_time: datetime
    ) -> Optional[datetime]:
        """Calculate next session start time."""
        # Implementation for calculating next session
        # This is a simplified version - full implementation would handle
        # weekends, holidays, etc.
        try:
            market_tz = ZoneInfo(rule.timezone)
            current_local = from_time.astimezone(market_tz)
            
            # Try today first
            today_session = await self._convert_to_utc(
                current_local.date(), rule.session_start, rule.timezone
            )
            
            if today_session > from_time:
                weekday = current_local.weekday()
                day_attrs = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
                if getattr(rule, day_attrs[weekday]):
                    return today_session
            
            # Look for next valid day
            for days_ahead in range(1, 8):
                next_date = current_local.date() + timedelta(days=days_ahead)
                weekday = next_date.weekday()
                day_attrs = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
                
                if getattr(rule, day_attrs[weekday]):
                    return await self._convert_to_utc(
                        next_date, rule.session_start, rule.timezone
                    )
            
            return None
            
        except Exception as e:
            logger.error(f"Error calculating next session: {str(e)}")
            return None
    
    def _cache_result(self, cache_key: str, result: Dict[str, Any]):
        """Cache result with expiry."""
        self._session_cache[cache_key] = result
        self._cache_expiry[cache_key] = datetime.now().timestamp() + self._cache_duration
    
    async def _process_session_override(
        self,
        override: SessionOverride,
        check_time: datetime
    ) -> Dict[str, Any]:
        """Process session override."""
        return {
            "status": override.override_status,
            "reason": f"Override: {override.reason}",
            "can_open_positions": override.allow_position_opening,
            "can_close_positions": override.allow_position_closing,
            "can_modify_orders": override.allow_trading,
            "current_session_end": override.override_end,
            "next_session_start": None  # Would need to calculate
        }
    
    async def _process_holiday_status(
        self,
        holiday: MarketHoliday,
        check_time: datetime
    ) -> Dict[str, Any]:
        """Process holiday status."""
        return {
            "status": holiday.market_status,
            "reason": f"Holiday: {holiday.holiday_name}",
            "can_open_positions": holiday.allow_position_opening,
            "can_close_positions": holiday.allow_position_closing,
            "can_modify_orders": holiday.allow_trading,
            "current_session_end": None,
            "next_session_start": None  # Would need to calculate
        }
    
    async def _apply_trading_restrictions(
        self,
        result: Dict[str, Any],
        restrictions: List[TradingRestriction]
    ) -> Dict[str, Any]:
        """Apply trading restrictions to result."""
        for restriction in restrictions:
            if restriction.restriction_type == "no_new_positions":
                result["can_open_positions"] = False
                result["reason"] = f"{result.get('reason', '')} - {restriction.reason}".strip(" -")
            elif restriction.restriction_type == "no_modifications":
                result["can_modify_orders"] = False
            elif restriction.restriction_type == "close_only":
                result["can_open_positions"] = False
                result["can_modify_orders"] = False
        
        return result
    
    async def _is_rule_active_on_date(
        self,
        rule: TradingSessionRule,
        check_date: datetime.date
    ) -> bool:
        """Check if rule is active on given date."""
        weekday = check_date.weekday()
        day_attrs = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        return getattr(rule, day_attrs[weekday])
    
    async def _is_session_blocked(
        self,
        session: AsyncSession,
        rule: TradingSessionRule,
        session_start: datetime
    ) -> bool:
        """Check if session is blocked by holidays or overrides."""
        # Check for holidays
        check_date = session_start.date()
        holiday_query = select(MarketHoliday).where(
            and_(
                MarketHoliday.session_rule_id == rule.id,
                func.date(MarketHoliday.holiday_date) == check_date
            )
        )
        
        result = await session.execute(holiday_query)
        if result.scalar_one_or_none():
            return True
        
        # Check for overrides
        override_query = select(SessionOverride).where(
            and_(
                SessionOverride.session_rule_id == rule.id,
                SessionOverride.is_active == True,
                SessionOverride.override_start <= session_start,
                SessionOverride.override_end >= session_start
            )
        )
        
        result = await session.execute(override_query)
        override = result.scalar_one_or_none()
        
        if override and override.override_status == MarketStatus.CLOSED:
            return True
        
        return False
