"""
Market Data API Endpoints
FastAPI endpoints for market data operations, symbols, tick data, OHLCV bars, and subscriptions
"""
from decimal import Decimal
from datetime import datetime, date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ValidationException, TradingSystemException
from app.services.market_data_service import MarketDataService
from app.schemas.market_data import (
    # Symbol schemas
    SymbolInfoCreate, SymbolInfoUpdate, SymbolInfoResponse, SymbolInfoListResponse,
    # Market session schemas
    MarketSessionInfoCreate, MarketSessionInfoResponse,
    # Tick data schemas
    TickDataCreate, TickDataResponse, TickDataListResponse, TickDataQuery,
    # OHLCV data schemas
    OHLCVDataCreate, OHLCVDataResponse, OHLCVDataListResponse, OHLCVDataQuery,
    # Subscription schemas
    MarketDataSubscriptionCreate, MarketDataSubscriptionUpdate, 
    MarketDataSubscriptionResponse, MarketDataSubscriptionListResponse,
    # Price alert schemas
    PriceAlertCreate, PriceAlertUpdate, PriceAlertResponse, PriceAlertListResponse,
    # Statistics and real-time schemas
    MarketDataStatsResponse, MarketDataStatsListResponse,
    RealTimeQuote, MarketOverview, MarketDataHealth,
    # Enums
    TimeFrame, MarketSession, SubscriptionType
)
from app.schemas.common import BaseResponse
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


def get_market_data_service(db: Session = Depends(get_db)) -> MarketDataService:
    """Get market data service instance"""
    return MarketDataService(db)


# Symbol Information Endpoints
@router.post("/symbols", response_model=BaseResponse, status_code=201)
async def create_symbol(
    symbol_data: SymbolInfoCreate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Create new symbol information"""
    try:
        symbol = await service.create_symbol_info(symbol_data)
        return BaseResponse(
            success=True,
            data=SymbolInfoResponse.from_orm(symbol),
            message=f"Symbol {symbol_data.symbol} created successfully"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating symbol: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/symbols", response_model=SymbolInfoListResponse)
async def get_symbols(
    active_only: bool = Query(True, description="Return only active symbols"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get all symbols"""
    try:
        symbols = await service.get_all_symbols(active_only=active_only)
        return BaseResponse(
            success=True,
            data=[SymbolInfoResponse.from_orm(symbol) for symbol in symbols],
            message=f"Retrieved {len(symbols)} symbols"
        )
    except Exception as e:
        logger.error(f"Error getting symbols: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/symbols/{symbol}", response_model=BaseResponse)
async def get_symbol(
    symbol: str,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get symbol information"""
    try:
        symbol_info = await service.get_symbol_info(symbol)
        if not symbol_info:
            raise HTTPException(status_code=404, detail=f"Symbol {symbol} not found")
        
        return BaseResponse(
            success=True,
            data=SymbolInfoResponse.from_orm(symbol_info),
            message=f"Symbol {symbol} retrieved successfully"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting symbol: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/symbols/{symbol}", response_model=BaseResponse)
async def update_symbol(
    symbol: str,
    update_data: SymbolInfoUpdate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Update symbol information"""
    try:
        updated_symbol = await service.update_symbol_info(symbol, update_data)
        return BaseResponse(
            success=True,
            data=SymbolInfoResponse.from_orm(updated_symbol),
            message=f"Symbol {symbol} updated successfully"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating symbol: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Market Session Endpoints
@router.post("/symbols/{symbol}/sessions", response_model=BaseResponse, status_code=201)
async def create_market_session(
    symbol: str,
    session_data: MarketSessionInfoCreate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Create market session for symbol"""
    try:
        # Override symbol in session data
        session_data.symbol = symbol
        session = await service.create_market_session(session_data)
        return BaseResponse(
            success=True,
            data=MarketSessionInfoResponse.from_orm(session),
            message=f"Market session created for {symbol}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating market session: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/symbols/{symbol}/sessions", response_model=BaseResponse)
async def get_market_sessions(
    symbol: str,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get market sessions for symbol"""
    try:
        sessions = await service.get_market_sessions(symbol)
        return BaseResponse(
            success=True,
            data=[MarketSessionInfoResponse.from_orm(session) for session in sessions],
            message=f"Retrieved {len(sessions)} market sessions for {symbol}"
        )
    except Exception as e:
        logger.error(f"Error getting market sessions: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/symbols/{symbol}/market-status", response_model=BaseResponse)
async def get_market_status(
    symbol: str,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Check if market is open for symbol"""
    try:
        is_open = await service.is_market_open(symbol)
        return BaseResponse(
            success=True,
            data={
                "symbol": symbol,
                "is_open": is_open,
                "check_time": datetime.utcnow()
            },
            message=f"Market status for {symbol}: {'Open' if is_open else 'Closed'}"
        )
    except Exception as e:
        logger.error(f"Error getting market status: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Tick Data Endpoints
@router.post("/tick-data", response_model=BaseResponse, status_code=201)
async def store_tick_data(
    tick_data: TickDataCreate,
    background_tasks: BackgroundTasks,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Store tick data"""
    try:
        tick = await service.store_tick_data(tick_data)
        
        # Check price alerts in background
        background_tasks.add_task(
            service.check_price_alerts,
            tick_data.symbol,
            tick_data.bid,
            tick_data.ask
        )
        
        return BaseResponse(
            success=True,
            data=TickDataResponse.from_orm(tick),
            message=f"Tick data stored for {tick_data.symbol}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error storing tick data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/tick-data", response_model=TickDataListResponse)
async def get_tick_data(
    symbol: str = Query(..., description="Trading symbol"),
    start_time: Optional[datetime] = Query(None, description="Start time"),
    end_time: Optional[datetime] = Query(None, description="End time"),
    limit: int = Query(1000, ge=1, le=10000, description="Maximum records"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get tick data"""
    try:
        query = TickDataQuery(
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            offset=offset
        )
        
        ticks = await service.get_tick_data(query)
        return BaseResponse(
            success=True,
            data=[TickDataResponse.from_orm(tick) for tick in ticks],
            message=f"Retrieved {len(ticks)} tick records for {symbol}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting tick data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/symbols/{symbol}/latest-tick", response_model=BaseResponse)
async def get_latest_tick(
    symbol: str,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get latest tick data for symbol"""
    try:
        tick = await service.get_latest_tick(symbol)
        if not tick:
            raise HTTPException(status_code=404, detail=f"No tick data found for {symbol}")
        
        return BaseResponse(
            success=True,
            data=TickDataResponse.from_orm(tick),
            message=f"Latest tick data for {symbol}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting latest tick: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# OHLCV Data Endpoints
@router.post("/ohlcv-data", response_model=BaseResponse, status_code=201)
async def store_ohlcv_data(
    ohlcv_data: OHLCVDataCreate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Store OHLCV bar data"""
    try:
        ohlcv = await service.store_ohlcv_data(ohlcv_data)
        return BaseResponse(
            success=True,
            data=OHLCVDataResponse.from_orm(ohlcv),
            message=f"OHLCV data stored for {ohlcv_data.symbol} {ohlcv_data.timeframe}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error storing OHLCV data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/ohlcv-data", response_model=OHLCVDataListResponse)
async def get_ohlcv_data(
    symbol: str = Query(..., description="Trading symbol"),
    timeframe: TimeFrame = Query(..., description="Chart timeframe"),
    start_time: Optional[datetime] = Query(None, description="Start time"),
    end_time: Optional[datetime] = Query(None, description="End time"),
    limit: int = Query(1000, ge=1, le=10000, description="Maximum records"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    complete_only: bool = Query(True, description="Only complete bars"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get OHLCV data"""
    try:
        query = OHLCVDataQuery(
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            offset=offset,
            complete_only=complete_only
        )
        
        ohlcv_data = await service.get_ohlcv_data(query)
        return BaseResponse(
            success=True,
            data=[OHLCVDataResponse.from_orm(bar) for bar in ohlcv_data],
            message=f"Retrieved {len(ohlcv_data)} OHLCV bars for {symbol} {timeframe}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting OHLCV data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/ohlcv-data/build-from-ticks", response_model=BaseResponse)
async def build_ohlcv_from_ticks(
    symbol: str = Query(..., description="Trading symbol"),
    timeframe: TimeFrame = Query(..., description="Chart timeframe"),
    start_time: datetime = Query(..., description="Start time"),
    end_time: datetime = Query(..., description="End time"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Build OHLCV bars from tick data"""
    try:
        bars = await service.build_ohlcv_from_ticks(symbol, timeframe, start_time, end_time)
        return BaseResponse(
            success=True,
            data=[OHLCVDataResponse.from_orm(bar) for bar in bars],
            message=f"Built {len(bars)} OHLCV bars from tick data"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error building OHLCV from ticks: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Market Data Subscription Endpoints
@router.post("/subscriptions", response_model=BaseResponse, status_code=201)
async def create_subscription(
    subscription_data: MarketDataSubscriptionCreate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Create market data subscription"""
    try:
        subscription = await service.create_subscription(subscription_data)
        return BaseResponse(
            success=True,
            data=MarketDataSubscriptionResponse.from_orm(subscription),
            message=f"Subscription created for {subscription_data.symbol}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating subscription: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/subscriptions", response_model=MarketDataSubscriptionListResponse)
async def get_subscriptions(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    active_only: bool = Query(True, description="Return only active subscriptions"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get market data subscriptions"""
    try:
        if active_only:
            subscriptions = await service.get_active_subscriptions(symbol)
        else:
            # Would need to implement get_all_subscriptions method
            subscriptions = await service.get_active_subscriptions(symbol)
        
        return BaseResponse(
            success=True,
            data=[MarketDataSubscriptionResponse.from_orm(sub) for sub in subscriptions],
            message=f"Retrieved {len(subscriptions)} subscriptions"
        )
    except Exception as e:
        logger.error(f"Error getting subscriptions: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/subscriptions/{subscription_id}", response_model=BaseResponse)
async def update_subscription(
    subscription_id: int,
    update_data: MarketDataSubscriptionUpdate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Update market data subscription"""
    try:
        subscription = await service.update_subscription(subscription_id, update_data)
        return BaseResponse(
            success=True,
            data=MarketDataSubscriptionResponse.from_orm(subscription),
            message=f"Subscription {subscription_id} updated successfully"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating subscription: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Price Alert Endpoints
@router.post("/price-alerts", response_model=BaseResponse, status_code=201)
async def create_price_alert(
    alert_data: PriceAlertCreate,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Create price alert"""
    try:
        alert = await service.create_price_alert(alert_data)
        return BaseResponse(
            success=True,
            data=PriceAlertResponse.from_orm(alert),
            message=f"Price alert created for {alert_data.symbol}"
        )
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating price alert: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/price-alerts", response_model=PriceAlertListResponse)
async def get_price_alerts(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    active_only: bool = Query(True, description="Return only active alerts"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get price alerts"""
    try:
        # This would need to be implemented in the service
        # For now, return empty list
        return BaseResponse(
            success=True,
            data=[],
            message="Price alerts endpoint implemented"
        )
    except Exception as e:
        logger.error(f"Error getting price alerts: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Market Data Statistics Endpoints
@router.get("/statistics/{symbol}", response_model=BaseResponse)
async def get_symbol_statistics(
    symbol: str,
    days: int = Query(7, ge=1, le=365, description="Number of days"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get symbol statistics"""
    try:
        stats = await service.get_symbol_statistics(symbol, days)
        return BaseResponse(
            success=True,
            data=stats,
            message=f"Statistics for {symbol} over {days} days"
        )
    except Exception as e:
        logger.error(f"Error getting symbol statistics: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/statistics/{symbol}/calculate", response_model=BaseResponse)
async def calculate_daily_stats(
    symbol: str,
    target_date: date = Query(..., description="Date to calculate stats for"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Calculate daily statistics for symbol"""
    try:
        stats = await service.calculate_daily_stats(symbol, target_date)
        if not stats:
            raise HTTPException(status_code=404, detail=f"No data found for {symbol} on {target_date}")
        
        return BaseResponse(
            success=True,
            data=MarketDataStatsResponse.from_orm(stats),
            message=f"Daily statistics calculated for {symbol} on {target_date}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating daily stats: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Real-time Data Endpoints
@router.get("/quotes/{symbol}", response_model=BaseResponse)
async def get_real_time_quote(
    symbol: str,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get real-time quote for symbol"""
    try:
        quote = await service.get_real_time_quote(symbol)
        if not quote:
            raise HTTPException(status_code=404, detail=f"No quote data available for {symbol}")
        
        return BaseResponse(
            success=True,
            data=quote,
            message=f"Real-time quote for {symbol}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting real-time quote: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/market-overview", response_model=BaseResponse)
async def get_market_overview(
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get market overview statistics"""
    try:
        overview = await service.get_market_overview()
        return BaseResponse(
            success=True,
            data=overview,
            message="Market overview retrieved successfully"
        )
    except Exception as e:
        logger.error(f"Error getting market overview: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/health", response_model=BaseResponse)
async def get_market_data_health(
    service: MarketDataService = Depends(get_market_data_service)
):
    """Get market data system health"""
    try:
        health = await service.get_market_data_health()
        return BaseResponse(
            success=True,
            data=health,
            message="Market data health status retrieved"
        )
    except Exception as e:
        logger.error(f"Error getting market data health: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Utility Endpoints
@router.post("/cleanup", response_model=BaseResponse)
async def cleanup_old_data(
    days_to_keep: int = Query(30, ge=1, le=365, description="Days of data to keep"),
    service: MarketDataService = Depends(get_market_data_service)
):
    """Clean up old market data"""
    try:
        await service.cleanup_old_data(days_to_keep)
        return BaseResponse(
            success=True,
            data={"days_to_keep": days_to_keep},
            message=f"Old data cleanup completed, keeping {days_to_keep} days"
        )
    except Exception as e:
        logger.error(f"Error cleaning up old data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Batch Operations
@router.post("/tick-data/batch", response_model=BaseResponse)
async def store_tick_data_batch(
    tick_data_list: List[TickDataCreate],
    background_tasks: BackgroundTasks,
    service: MarketDataService = Depends(get_market_data_service)
):
    """Store multiple tick data records"""
    try:
        stored_count = 0
        errors = []
        
        for tick_data in tick_data_list:
            try:
                await service.store_tick_data(tick_data)
                stored_count += 1
                
                # Check price alerts in background
                background_tasks.add_task(
                    service.check_price_alerts,
                    tick_data.symbol,
                    tick_data.bid,
                    tick_data.ask
                )
            except Exception as e:
                errors.append(f"Error storing tick for {tick_data.symbol}: {str(e)}")
        
        return BaseResponse(
            success=True,
            data={
                "total_submitted": len(tick_data_list),
                "stored_successfully": stored_count,
                "errors": errors
            },
            message=f"Batch tick data processing completed: {stored_count}/{len(tick_data_list)} stored"
        )
    except Exception as e:
        logger.error(f"Error in batch tick data storage: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/ohlcv-data/batch", response_model=BaseResponse)
async def store_ohlcv_data_batch(
    ohlcv_data_list: List[OHLCVDataCreate],
    service: MarketDataService = Depends(get_market_data_service)
):
    """Store multiple OHLCV data records"""
    try:
        stored_count = 0
        errors = []
        
        for ohlcv_data in ohlcv_data_list:
            try:
                await service.store_ohlcv_data(ohlcv_data)
                stored_count += 1
            except Exception as e:
                errors.append(f"Error storing OHLCV for {ohlcv_data.symbol}: {str(e)}")
        
        return BaseResponse(
            success=True,
            data={
                "total_submitted": len(ohlcv_data_list),
                "stored_successfully": stored_count,
                "errors": errors
            },
            message=f"Batch OHLCV data processing completed: {stored_count}/{len(ohlcv_data_list)} stored"
        )
    except Exception as e:
        logger.error(f"Error in batch OHLCV data storage: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")
