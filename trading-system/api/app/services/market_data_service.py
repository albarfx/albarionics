"""
Market Data Service
Core business logic for market data management, tick data, OHLCV bars, and real-time streaming
"""
import logging
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Tuple, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc, func, text
import asyncio
import json
from collections import defaultdict

from app.models.market_data import (
    SymbolInfo, MarketSessionInfo, TickData, OHLCVData, 
    MarketDataSubscription, MarketDataStats, PriceAlert,
    TimeFrame, MarketSession, MarketDataUtils
)
from app.schemas.market_data import (
    SymbolInfoCreate, SymbolInfoUpdate, MarketSessionInfoCreate,
    TickDataCreate, OHLCVDataCreate, MarketDataSubscriptionCreate,
    MarketDataSubscriptionUpdate, PriceAlertCreate, PriceAlertUpdate,
    TickDataQuery, OHLCVDataQuery, TickDataMessage, OHLCVDataMessage,
    MarketStatusMessage, RealTimeQuote, MarketOverview, MarketDataHealth
)
from app.services.base_service import BaseService
from app.core.exceptions import ValidationException, TradingSystemException
from app.core.logging import get_logger

logger = get_logger(__name__)


class MarketDataService(BaseService):
    """Market data service for managing symbols, tick data, and OHLCV bars"""

    def __init__(self, db: Session):
        super().__init__(db)
        self.logger = logger
        self._price_cache = {}  # In-memory price cache
        self._subscription_cache = {}  # Active subscriptions cache

    # Symbol Information Management
    async def create_symbol_info(self, symbol_data: SymbolInfoCreate) -> SymbolInfo:
        """Create new symbol information"""
        try:
            # Check if symbol already exists
            existing = self.db.query(SymbolInfo).filter(
                SymbolInfo.symbol == symbol_data.symbol.upper()
            ).first()
            
            if existing:
                raise ValidationException(f"Symbol {symbol_data.symbol} already exists")

            # Create symbol info
            symbol_info = SymbolInfo(**symbol_data.dict())
            self.db.add(symbol_info)
            self.db.commit()
            self.db.refresh(symbol_info)

            self.logger.info(f"Created symbol info for {symbol_data.symbol}")
            return symbol_info

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating symbol info: {str(e)}")
            raise

    async def update_symbol_info(self, symbol: str, update_data: SymbolInfoUpdate) -> SymbolInfo:
        """Update symbol information"""
        try:
            symbol_info = self.db.query(SymbolInfo).filter(
                SymbolInfo.symbol == symbol.upper()
            ).first()
            
            if not symbol_info:
                raise ValidationException(f"Symbol {symbol} not found")

            # Update fields
            for field, value in update_data.dict(exclude_unset=True).items():
                setattr(symbol_info, field, value)

            self.db.commit()
            self.db.refresh(symbol_info)

            self.logger.info(f"Updated symbol info for {symbol}")
            return symbol_info

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating symbol info: {str(e)}")
            raise

    async def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get symbol information"""
        return self.db.query(SymbolInfo).filter(
            SymbolInfo.symbol == symbol.upper()
        ).first()

    async def get_all_symbols(self, active_only: bool = True) -> List[SymbolInfo]:
        """Get all symbols"""
        query = self.db.query(SymbolInfo)
        if active_only:
            query = query.filter(SymbolInfo.is_active == True)
        return query.order_by(SymbolInfo.symbol).all()

    # Market Session Management
    async def create_market_session(self, session_data: MarketSessionInfoCreate) -> MarketSessionInfo:
        """Create market session information"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(session_data.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {session_data.symbol} not found")

            # Create session info
            session_dict = session_data.dict()
            session_dict['symbol_id'] = symbol_info.id
            del session_dict['symbol']

            session_info = MarketSessionInfo(**session_dict)
            self.db.add(session_info)
            self.db.commit()
            self.db.refresh(session_info)

            self.logger.info(f"Created market session for {session_data.symbol}")
            return session_info

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating market session: {str(e)}")
            raise

    async def get_market_sessions(self, symbol: str) -> List[MarketSessionInfo]:
        """Get market sessions for symbol"""
        symbol_info = await self.get_symbol_info(symbol)
        if not symbol_info:
            return []

        return self.db.query(MarketSessionInfo).filter(
            and_(
                MarketSessionInfo.symbol_id == symbol_info.id,
                MarketSessionInfo.is_active == True
            )
        ).all()

    async def is_market_open(self, symbol: str, check_time: Optional[datetime] = None) -> bool:
        """Check if market is open for symbol"""
        if check_time is None:
            check_time = datetime.utcnow()

        sessions = await self.get_market_sessions(symbol)
        return MarketDataUtils.is_market_open(sessions, check_time)

    # Tick Data Management
    async def store_tick_data(self, tick_data: TickDataCreate) -> TickData:
        """Store tick data"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(tick_data.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {tick_data.symbol} not found")

            # Validate tick data
            if tick_data.ask <= tick_data.bid:
                raise ValidationException("Ask price must be greater than bid price")

            # Calculate spread if not provided
            spread = tick_data.spread
            if spread is None:
                spread = MarketDataUtils.calculate_spread_points(
                    tick_data.bid, tick_data.ask, symbol_info.point
                )

            # Create tick data
            tick_dict = tick_data.dict()
            tick_dict['symbol_id'] = symbol_info.id
            tick_dict['spread'] = spread
            del tick_dict['symbol']

            tick = TickData(**tick_dict)
            self.db.add(tick)
            self.db.commit()
            self.db.refresh(tick)

            # Update price cache
            self._update_price_cache(tick_data.symbol, tick_data.bid, tick_data.ask, tick_data.timestamp)

            # Update symbol spread
            await self._update_symbol_spread(symbol_info, spread)

            # Trigger real-time notifications
            await self._notify_tick_subscribers(tick_data.symbol, tick)

            return tick

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error storing tick data: {str(e)}")
            raise

    async def get_tick_data(self, query: TickDataQuery) -> List[TickData]:
        """Get tick data based on query parameters"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(query.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {query.symbol} not found")

            # Build query
            db_query = self.db.query(TickData).filter(TickData.symbol_id == symbol_info.id)

            if query.start_time:
                db_query = db_query.filter(TickData.timestamp >= query.start_time)
            if query.end_time:
                db_query = db_query.filter(TickData.timestamp <= query.end_time)

            # Apply pagination
            db_query = db_query.order_by(desc(TickData.timestamp))
            db_query = db_query.offset(query.offset).limit(query.limit)

            return db_query.all()

        except Exception as e:
            self.logger.error(f"Error getting tick data: {str(e)}")
            raise

    async def get_latest_tick(self, symbol: str) -> Optional[TickData]:
        """Get latest tick data for symbol"""
        symbol_info = await self.get_symbol_info(symbol)
        if not symbol_info:
            return None

        return self.db.query(TickData).filter(
            TickData.symbol_id == symbol_info.id
        ).order_by(desc(TickData.timestamp)).first()

    # OHLCV Data Management
    async def store_ohlcv_data(self, ohlcv_data: OHLCVDataCreate) -> OHLCVData:
        """Store OHLCV bar data"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(ohlcv_data.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {ohlcv_data.symbol} not found")

            # Validate OHLCV data
            self._validate_ohlcv_data(ohlcv_data)

            # Check for existing bar
            existing = self.db.query(OHLCVData).filter(
                and_(
                    OHLCVData.symbol_id == symbol_info.id,
                    OHLCVData.timeframe == ohlcv_data.timeframe.value,
                    OHLCVData.timestamp == ohlcv_data.timestamp
                )
            ).first()

            if existing:
                # Update existing bar
                for field, value in ohlcv_data.dict(exclude={'symbol'}).items():
                    setattr(existing, field, value)
                existing.updated_at = datetime.utcnow()
                ohlcv = existing
            else:
                # Create new bar
                ohlcv_dict = ohlcv_data.dict()
                ohlcv_dict['symbol_id'] = symbol_info.id
                del ohlcv_dict['symbol']

                ohlcv = OHLCVData(**ohlcv_dict)
                self.db.add(ohlcv)

            self.db.commit()
            self.db.refresh(ohlcv)

            # Trigger real-time notifications
            await self._notify_ohlcv_subscribers(ohlcv_data.symbol, ohlcv)

            return ohlcv

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error storing OHLCV data: {str(e)}")
            raise

    async def get_ohlcv_data(self, query: OHLCVDataQuery) -> List[OHLCVData]:
        """Get OHLCV data based on query parameters"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(query.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {query.symbol} not found")

            # Build query
            db_query = self.db.query(OHLCVData).filter(
                and_(
                    OHLCVData.symbol_id == symbol_info.id,
                    OHLCVData.timeframe == query.timeframe.value
                )
            )

            if query.start_time:
                db_query = db_query.filter(OHLCVData.timestamp >= query.start_time)
            if query.end_time:
                db_query = db_query.filter(OHLCVData.timestamp <= query.end_time)
            if query.complete_only:
                db_query = db_query.filter(OHLCVData.is_complete == True)

            # Apply pagination
            db_query = db_query.order_by(desc(OHLCVData.timestamp))
            db_query = db_query.offset(query.offset).limit(query.limit)

            return db_query.all()

        except Exception as e:
            self.logger.error(f"Error getting OHLCV data: {str(e)}")
            raise

    async def build_ohlcv_from_ticks(
        self, 
        symbol: str, 
        timeframe: TimeFrame, 
        start_time: datetime, 
        end_time: datetime
    ) -> List[OHLCVData]:
        """Build OHLCV bars from tick data"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {symbol} not found")

            # Get timeframe duration
            timeframe_seconds = MarketDataUtils.get_timeframe_seconds(timeframe)
            
            # Get tick data
            ticks = self.db.query(TickData).filter(
                and_(
                    TickData.symbol_id == symbol_info.id,
                    TickData.timestamp >= start_time,
                    TickData.timestamp <= end_time
                )
            ).order_by(TickData.timestamp).all()

            if not ticks:
                return []

            # Group ticks into bars
            bars = []
            current_bar_start = self._align_timestamp_to_timeframe(start_time, timeframe_seconds)
            
            while current_bar_start < end_time:
                bar_end = current_bar_start + timedelta(seconds=timeframe_seconds)
                
                # Get ticks for this bar
                bar_ticks = [
                    tick for tick in ticks 
                    if current_bar_start <= tick.timestamp < bar_end
                ]
                
                if bar_ticks:
                    # Build OHLCV bar
                    bar = self._build_ohlcv_bar(
                        symbol_info.id, timeframe, current_bar_start, bar_end, bar_ticks
                    )
                    bars.append(bar)
                
                current_bar_start = bar_end

            return bars

        except Exception as e:
            self.logger.error(f"Error building OHLCV from ticks: {str(e)}")
            raise

    # Market Data Subscriptions
    async def create_subscription(self, subscription_data: MarketDataSubscriptionCreate) -> MarketDataSubscription:
        """Create market data subscription"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(subscription_data.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {subscription_data.symbol} not found")

            # Create subscription
            sub_dict = subscription_data.dict()
            sub_dict['symbol_id'] = symbol_info.id
            del sub_dict['symbol']

            subscription = MarketDataSubscription(**sub_dict)
            self.db.add(subscription)
            self.db.commit()
            self.db.refresh(subscription)

            # Add to subscription cache
            self._add_to_subscription_cache(subscription)

            self.logger.info(f"Created market data subscription for {subscription_data.symbol}")
            return subscription

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating subscription: {str(e)}")
            raise

    async def update_subscription(self, subscription_id: int, update_data: MarketDataSubscriptionUpdate) -> MarketDataSubscription:
        """Update market data subscription"""
        try:
            subscription = self.db.query(MarketDataSubscription).filter(
                MarketDataSubscription.id == subscription_id
            ).first()
            
            if not subscription:
                raise ValidationException(f"Subscription {subscription_id} not found")

            # Update fields
            for field, value in update_data.dict(exclude_unset=True).items():
                setattr(subscription, field, value)

            subscription.last_activity = datetime.utcnow()
            self.db.commit()
            self.db.refresh(subscription)

            # Update subscription cache
            self._update_subscription_cache(subscription)

            return subscription

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating subscription: {str(e)}")
            raise

    async def get_active_subscriptions(self, symbol: Optional[str] = None) -> List[MarketDataSubscription]:
        """Get active market data subscriptions"""
        query = self.db.query(MarketDataSubscription).filter(
            MarketDataSubscription.is_active == True
        )

        if symbol:
            symbol_info = await self.get_symbol_info(symbol)
            if symbol_info:
                query = query.filter(MarketDataSubscription.symbol_id == symbol_info.id)

        return query.all()

    # Price Alerts
    async def create_price_alert(self, alert_data: PriceAlertCreate) -> PriceAlert:
        """Create price alert"""
        try:
            # Get symbol info
            symbol_info = await self.get_symbol_info(alert_data.symbol)
            if not symbol_info:
                raise ValidationException(f"Symbol {alert_data.symbol} not found")

            # Create alert
            alert_dict = alert_data.dict()
            alert_dict['symbol_id'] = symbol_info.id
            del alert_dict['symbol']

            alert = PriceAlert(**alert_dict)
            self.db.add(alert)
            self.db.commit()
            self.db.refresh(alert)

            self.logger.info(f"Created price alert for {alert_data.symbol}")
            return alert

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating price alert: {str(e)}")
            raise

    async def check_price_alerts(self, symbol: str, current_bid: Decimal, current_ask: Decimal):
        """Check and trigger price alerts"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info:
                return

            # Get active alerts for symbol
            alerts = self.db.query(PriceAlert).filter(
                and_(
                    PriceAlert.symbol_id == symbol_info.id,
                    PriceAlert.is_active == True,
                    PriceAlert.is_triggered == False
                )
            ).all()

            for alert in alerts:
                if await self._should_trigger_alert(alert, current_bid, current_ask):
                    await self._trigger_price_alert(alert, current_bid, current_ask)

        except Exception as e:
            self.logger.error(f"Error checking price alerts: {str(e)}")

    # Market Data Statistics
    async def calculate_daily_stats(self, symbol: str, target_date: date) -> Optional[MarketDataStats]:
        """Calculate daily market data statistics"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info:
                return None

            # Get tick data for the day
            start_time = datetime.combine(target_date, datetime.min.time())
            end_time = start_time + timedelta(days=1)

            ticks = self.db.query(TickData).filter(
                and_(
                    TickData.symbol_id == symbol_info.id,
                    TickData.timestamp >= start_time,
                    TickData.timestamp < end_time
                )
            ).all()

            if not ticks:
                return None

            # Calculate statistics
            stats_data = self._calculate_tick_statistics(symbol_info.id, target_date, ticks)

            # Check for existing stats
            existing_stats = self.db.query(MarketDataStats).filter(
                and_(
                    MarketDataStats.symbol_id == symbol_info.id,
                    MarketDataStats.date == target_date
                )
            ).first()

            if existing_stats:
                # Update existing
                for key, value in stats_data.items():
                    setattr(existing_stats, key, value)
                existing_stats.updated_at = datetime.utcnow()
                stats = existing_stats
            else:
                # Create new
                stats = MarketDataStats(**stats_data)
                self.db.add(stats)

            self.db.commit()
            self.db.refresh(stats)

            return stats

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error calculating daily stats: {str(e)}")
            raise

    # Real-time Data Methods
    async def get_real_time_quote(self, symbol: str) -> Optional[RealTimeQuote]:
        """Get real-time quote for symbol"""
        try:
            # Check cache first
            if symbol in self._price_cache:
                cache_data = self._price_cache[symbol]
                return RealTimeQuote(
                    symbol=symbol,
                    bid=cache_data['bid'],
                    ask=cache_data['ask'],
                    spread=cache_data['spread'],
                    timestamp=cache_data['timestamp'],
                    change=cache_data.get('change'),
                    change_percent=cache_data.get('change_percent')
                )

            # Fallback to database
            latest_tick = await self.get_latest_tick(symbol)
            if not latest_tick:
                return None

            return RealTimeQuote(
                symbol=symbol,
                bid=latest_tick.bid,
                ask=latest_tick.ask,
                spread=latest_tick.spread or 0,
                timestamp=latest_tick.timestamp
            )

        except Exception as e:
            self.logger.error(f"Error getting real-time quote: {str(e)}")
            return None

    async def get_market_overview(self) -> MarketOverview:
        """Get market overview statistics"""
        try:
            total_symbols = self.db.query(SymbolInfo).count()
            active_symbols = self.db.query(SymbolInfo).filter(SymbolInfo.is_active == True).count()
            
            total_subscriptions = self.db.query(MarketDataSubscription).count()
            active_subscriptions = self.db.query(MarketDataSubscription).filter(
                MarketDataSubscription.is_active == True
            ).count()

            # Calculate tick rate (simplified)
            tick_rate = len(self._price_cache) * 10  # Rough estimate

            # Calculate average data quality
            avg_quality = self.db.query(func.avg(MarketDataStats.data_quality_score)).filter(
                MarketDataStats.date >= date.today() - timedelta(days=7)
            ).scalar() or Decimal('0')

            return MarketOverview(
                total_symbols=total_symbols,
                active_symbols=active_symbols,
                total_subscriptions=total_subscriptions,
                active_subscriptions=active_subscriptions,
                tick_rate_per_second=tick_rate,
                data_quality_avg=avg_quality,
                last_updated=datetime.utcnow()
            )

        except Exception as e:
            self.logger.error(f"Error getting market overview: {str(e)}")
            raise

    async def get_market_data_health(self) -> MarketDataHealth:
        """Get market data system health status"""
        try:
            # Calculate health metrics
            current_time = datetime.utcnow()
            
            # Check tick data lag
            latest_tick_time = self.db.query(func.max(TickData.timestamp)).scalar()
            tick_lag_ms = 0
            if latest_tick_time:
                tick_lag_ms = int((current_time - latest_tick_time).total_seconds() * 1000)

            # Check OHLCV data lag
            latest_ohlcv_time = self.db.query(func.max(OHLCVData.updated_at)).scalar()
            ohlcv_lag_ms = 0
            if latest_ohlcv_time:
                ohlcv_lag_ms = int((current_time - latest_ohlcv_time).total_seconds() * 1000)

            # Count subscription errors
            subscription_errors = self.db.query(MarketDataSubscription).filter(
                MarketDataSubscription.error_count > 0
            ).count()

            # Count data quality issues
            data_quality_issues = self.db.query(MarketDataStats).filter(
                and_(
                    MarketDataStats.date >= date.today() - timedelta(days=1),
                    MarketDataStats.data_quality_score < 80
                )
            ).count()

            # Determine overall status
            status = "healthy"
            if tick_lag_ms > 5000 or ohlcv_lag_ms > 60000:
                status = "degraded"
            if tick_lag_ms > 30000 or subscription_errors > 10:
                status = "down"

            return MarketDataHealth(
                status=status,
                tick_data_lag_ms=tick_lag_ms,
                ohlcv_data_lag_ms=ohlcv_lag_ms,
                subscription_errors=subscription_errors,
                data_quality_issues=data_quality_issues,
                last_health_check=current_time
            )

        except Exception as e:
            self.logger.error(f"Error getting market data health: {str(e)}")
            raise

    # Helper Methods
    def _validate_ohlcv_data(self, ohlcv_data: OHLCVDataCreate):
        """Validate OHLCV data consistency"""
        if ohlcv_data.high_price < max(ohlcv_data.open_price, ohlcv_data.close_price):
            raise ValidationException("High price must be >= max(open, close)")
        
        if ohlcv_data.low_price > min(ohlcv_data.open_price, ohlcv_data.close_price):
            raise ValidationException("Low price must be <= min(open, close)")
        
        if ohlcv_data.close_time <= ohlcv_data.timestamp:
            raise ValidationException("Close time must be after open time")

    def _update_price_cache(self, symbol: str, bid: Decimal, ask: Decimal, timestamp: datetime):
        """Update in-memory price cache"""
        spread = int((ask - bid) * 10000)  # Simplified spread calculation
        
        # Calculate change if previous price exists
        change = None
        change_percent = None
        if symbol in self._price_cache:
            prev_bid = self._price_cache[symbol]['bid']
            change = bid - prev_bid
            if prev_bid > 0:
                change_percent = (change / prev_bid) * 100

        self._price_cache[symbol] = {
            'bid': bid,
            'ask': ask,
            'spread': spread,
            'timestamp': timestamp,
            'change': change,
            'change_percent': change_percent
        }

    async def _update_symbol_spread(self, symbol_info: SymbolInfo, spread: int):
        """Update symbol's current spread"""
        try:
            symbol_info.spread = spread
            self.db.commit()
        except Exception as e:
            self.logger.error(f"Error updating symbol spread: {str(e)}")

    def _align_timestamp_to_timeframe(self, timestamp: datetime, timeframe_seconds: int) -> datetime:
        """Align timestamp to timeframe boundary"""
        total_seconds = int(timestamp.timestamp())
        aligned_seconds = (total_seconds // timeframe_seconds) * timeframe_seconds
        return datetime.fromtimestamp(aligned_seconds)

    def _build_ohlcv_bar(
        self, 
        symbol_id: int, 
        timeframe: TimeFrame, 
        start_time: datetime, 
        end_time: datetime, 
        ticks: List[TickData]
    ) -> OHLCVData:
        """Build OHLCV bar from tick data"""
        if not ticks:
            raise ValueError("No ticks provided for bar construction")

        # Calculate OHLCV values
        open_price = ticks[0].bid  # Use first tick bid as open
        close_price = ticks[-1].bid  # Use last tick bid as close
        high_price = max(max(tick.bid, tick.ask) for tick in ticks)
        low_price = min(min(tick.bid, tick.ask) for tick in ticks)
        
        # Calculate volume
        tick_volume = sum(tick.volume or Decimal('1') for tick in ticks)
        real_volume = sum(tick.real_volume or Decimal('0') for tick in ticks)
        
        # Calculate average spread
        spreads = [tick.spread for tick in ticks if tick.spread is not None]
        avg_spread = int(sum(spreads) / len(spreads)) if spreads else None

        return OHLCVData(
            symbol_id=symbol_id,
            timeframe=timeframe.value,
            open_price=open_price,
            high_price=high_price,
            low_price=low_price,
            close_price=close_price,
            tick_volume=tick_volume,
            real_volume=real_volume if real_volume > 0 else None,
            timestamp=start_time,
            close_time=end_time,
            spread=avg_spread,
            ticks_count=len(ticks),
            is_complete=True,
            data_source="MT5"
        )

    def _calculate_tick_statistics(self, symbol_id: int, target_date: date, ticks: List[TickData]) -> Dict:
        """Calculate statistics from tick data"""
        if not ticks:
            return {}

        bids = [tick.bid for tick in ticks]
        asks = [tick.ask for tick in ticks]
        volumes = [tick.volume or Decimal('1') for tick in ticks]
        spreads = [tick.spread for tick in ticks if tick.spread is not None]

        return {
            'symbol_id': symbol_id,
            'date': target_date,
            'total_ticks': len(ticks),
            'valid_ticks': len(ticks),  # Simplified - all stored ticks are valid
            'invalid_ticks': 0,
            'duplicate_ticks': 0,
            'min_bid': min(bids),
            'max_bid': max(bids),
            'min_ask': min(asks),
            'max_ask': max(asks),
            'avg_spread': Decimal(str(sum(spreads) / len(spreads))) if spreads else None,
            'total_volume': sum(volumes),
            'avg_volume_per_tick': sum(volumes) / len(volumes) if volumes else None,
            'data_gaps_count': 0,  # Would need gap analysis
            'max_gap_seconds': None,
            'data_quality_score': Decimal('95.0'),  # Simplified quality score
            'session_start': ticks[0].timestamp,
            'session_end': ticks[-1].timestamp,
            'active_hours': Decimal(str((ticks[-1].timestamp - ticks[0].timestamp).total_seconds() / 3600))
        }

    def _add_to_subscription_cache(self, subscription: MarketDataSubscription):
        """Add subscription to cache"""
        if subscription.symbol_id not in self._subscription_cache:
            self._subscription_cache[subscription.symbol_id] = []
        self._subscription_cache[subscription.symbol_id].append(subscription)

    def _update_subscription_cache(self, subscription: MarketDataSubscription):
        """Update subscription in cache"""
        if subscription.symbol_id in self._subscription_cache:
            # Find and update the subscription
            for i, cached_sub in enumerate(self._subscription_cache[subscription.symbol_id]):
                if cached_sub.id == subscription.id:
                    self._subscription_cache[subscription.symbol_id][i] = subscription
                    break

    async def _notify_tick_subscribers(self, symbol: str, tick: TickData):
        """Notify tick data subscribers"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info or symbol_info.id not in self._subscription_cache:
                return

            # Create tick message
            message = TickDataMessage(
                symbol=symbol,
                bid=tick.bid,
                ask=tick.ask,
                last=tick.last,
                volume=tick.volume,
                timestamp=tick.timestamp,
                spread=tick.spread
            )

            # Send to subscribers (would integrate with WebSocket manager)
            subscribers = self._subscription_cache[symbol_info.id]
            for subscription in subscribers:
                if subscription.subscription_type in ['tick', 'both'] and subscription.is_active:
                    # Would send message via WebSocket
                    self.logger.debug(f"Sending tick data to subscriber {subscription.client_id}")

        except Exception as e:
            self.logger.error(f"Error notifying tick subscribers: {str(e)}")

    async def _notify_ohlcv_subscribers(self, symbol: str, ohlcv: OHLCVData):
        """Notify OHLCV data subscribers"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info or symbol_info.id not in self._subscription_cache:
                return

            # Create OHLCV message
            message = OHLCVDataMessage(
                symbol=symbol,
                timeframe=TimeFrame(ohlcv.timeframe),
                open_price=ohlcv.open_price,
                high_price=ohlcv.high_price,
                low_price=ohlcv.low_price,
                close_price=ohlcv.close_price,
                tick_volume=ohlcv.tick_volume,
                timestamp=ohlcv.timestamp,
                is_complete=ohlcv.is_complete
            )

            # Send to subscribers
            subscribers = self._subscription_cache[symbol_info.id]
            for subscription in subscribers:
                if subscription.subscription_type in ['ohlcv', 'both'] and subscription.is_active:
                    # Check if timeframe matches subscription
                    if subscription.timeframes:
                        timeframes = subscription.timeframes.split(',')
                        if ohlcv.timeframe not in timeframes:
                            continue
                    
                    # Would send message via WebSocket
                    self.logger.debug(f"Sending OHLCV data to subscriber {subscription.client_id}")

        except Exception as e:
            self.logger.error(f"Error notifying OHLCV subscribers: {str(e)}")

    async def _should_trigger_alert(self, alert: PriceAlert, current_bid: Decimal, current_ask: Decimal) -> bool:
        """Check if price alert should be triggered"""
        if not alert.target_price:
            return False

        # Use mid price for comparison
        mid_price = (current_bid + current_ask) / 2

        if alert.condition == '>':
            return mid_price > alert.target_price
        elif alert.condition == '<':
            return mid_price < alert.target_price
        elif alert.condition == '>=':
            return mid_price >= alert.target_price
        elif alert.condition == '<=':
            return mid_price <= alert.target_price
        elif alert.condition == '==':
            return abs(mid_price - alert.target_price) < Decimal('0.00001')
        elif alert.condition == '!=':
            return abs(mid_price - alert.target_price) >= Decimal('0.00001')

        return False

    async def _trigger_price_alert(self, alert: PriceAlert, current_bid: Decimal, current_ask: Decimal):
        """Trigger price alert"""
        try:
            # Update alert status
            alert.is_triggered = True
            alert.trigger_count += 1
            alert.last_triggered = datetime.utcnow()

            # Deactivate if it's a one-time alert
            if alert.trigger_count >= 1:
                alert.is_active = False

            self.db.commit()

            # Send notifications (would integrate with notification service)
            mid_price = (current_bid + current_ask) / 2
            self.logger.info(f"Price alert triggered: {alert.title} at price {mid_price}")

            # Would send email, SMS, webhook notifications based on alert settings

        except Exception as e:
            self.logger.error(f"Error triggering price alert: {str(e)}")

    # Additional utility methods
    async def cleanup_old_data(self, days_to_keep: int = 30):
        """Clean up old tick data and statistics"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)

            # Clean up old tick data
            deleted_ticks = self.db.query(TickData).filter(
                TickData.timestamp < cutoff_date
            ).delete()

            # Clean up old statistics
            deleted_stats = self.db.query(MarketDataStats).filter(
                MarketDataStats.date < cutoff_date.date()
            ).delete()

            self.db.commit()

            self.logger.info(f"Cleaned up {deleted_ticks} old tick records and {deleted_stats} old stats")

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error cleaning up old data: {str(e)}")

    async def get_symbol_statistics(self, symbol: str, days: int = 7) -> Dict[str, Any]:
        """Get comprehensive symbol statistics"""
        try:
            symbol_info = await self.get_symbol_info(symbol)
            if not symbol_info:
                return {}

            end_date = date.today()
            start_date = end_date - timedelta(days=days)

            # Get statistics for the period
            stats = self.db.query(MarketDataStats).filter(
                and_(
                    MarketDataStats.symbol_id == symbol_info.id,
                    MarketDataStats.date >= start_date,
                    MarketDataStats.date <= end_date
                )
            ).all()

            if not stats:
                return {}

            # Aggregate statistics
            total_ticks = sum(s.total_ticks for s in stats)
            avg_spread = sum(s.avg_spread for s in stats if s.avg_spread) / len([s for s in stats if s.avg_spread])
            avg_quality = sum(s.data_quality_score for s in stats if s.data_quality_score) / len([s for s in stats if s.data_quality_score])

            return {
                'symbol': symbol,
                'period_days': days,
                'total_ticks': total_ticks,
                'avg_daily_ticks': total_ticks / days if days > 0 else 0,
                'avg_spread': float(avg_spread) if avg_spread else None,
                'avg_data_quality': float(avg_quality) if avg_quality else None,
                'trading_days': len(stats),
                'latest_stats': stats[-1] if stats else None
            }

        except Exception as e:
            self.logger.error(f"Error getting symbol statistics: {str(e)}")
            return {}
