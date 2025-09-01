"""
Performance Analytics API Endpoints

Comprehensive performance analysis endpoints providing:
- Real-time P&L calculations with attribution analysis
- Performance metrics (Sharpe, Sortino, Calmar ratios)
- Trade analysis and statistics with detailed breakdowns
- Benchmark comparisons and relative performance
- Risk-adjusted return calculations
- Performance dashboards and reporting
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc

from app.core.database import get_db
from app.core.exceptions import ValidationException, TradingSystemException
from app.models.performance import (
    PerformanceMetrics, TradeAnalysis, BenchmarkData, PerformanceComparison,
    PerformanceAttribution, PerformanceSummary, PerformancePeriod,
    BenchmarkType, TradeClassification
)
from app.schemas.performance import (
    PerformanceMetricsResponse, PerformanceMetricsCreate,
    TradeAnalysisResponse, TradeAnalysisCreate,
    BenchmarkDataResponse, BenchmarkDataCreate,
    PerformanceComparisonResponse, PerformanceComparisonCreate,
    PerformanceAttributionResponse, PerformanceAttributionCreate,
    PerformanceSummaryResponse, PerformanceSummaryCreate,
    PerformanceDashboard, PerformanceReport,
    BatchPerformanceRequest, BatchPerformanceStatus,
    PerformanceHealthResponse
)
from app.schemas.common import ListResponse, BaseResponse
from app.services.performance_service import PerformanceService

router = APIRouter()
logger = logging.getLogger(__name__)


def get_performance_service(db: AsyncSession = Depends(get_db)) -> PerformanceService:
    """Dependency to get performance service instance"""
    return PerformanceService(db)


@router.post("/metrics/calculate", response_model=PerformanceMetricsResponse)
async def calculate_performance_metrics(
    account_id: UUID,
    period_type: PerformancePeriod,
    start_date: datetime,
    end_date: datetime,
    strategy_id: Optional[UUID] = None,
    benchmark_id: Optional[UUID] = None,
    risk_free_rate: Optional[float] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Calculate comprehensive performance metrics for an account/strategy
    
    Args:
        account_id: Account identifier
        period_type: Performance calculation period
        start_date: Analysis start date
        end_date: Analysis end date
        strategy_id: Optional strategy identifier
        benchmark_id: Optional benchmark for comparison
        risk_free_rate: Risk-free rate for ratio calculations
        
    Returns:
        Calculated performance metrics
    """
    try:
        if start_date >= end_date:
            raise ValidationException("Start date must be before end date")
        
        if (end_date - start_date).days > 365 * 5:  # 5 year limit
            raise ValidationException("Analysis period cannot exceed 5 years")
        
        from decimal import Decimal
        risk_free_decimal = Decimal(str(risk_free_rate)) if risk_free_rate else None
        
        metrics = await service.calculate_performance_metrics(
            account_id=account_id,
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            strategy_id=strategy_id,
            benchmark_id=benchmark_id,
            risk_free_rate=risk_free_decimal
        )
        
        logger.info(f"Performance metrics calculated for account {account_id}")
        return metrics
        
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Performance metrics calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Performance calculation failed")


@router.get("/metrics/{account_id}", response_model=ListResponse[PerformanceMetricsResponse])
async def get_performance_metrics(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    period_type: Optional[PerformancePeriod] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get performance metrics history for an account/strategy
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy filter
        period_type: Optional period type filter
        start_date: Optional start date filter
        end_date: Optional end date filter
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        Paginated list of performance metrics
    """
    try:
        query = select(PerformanceMetrics).where(
            PerformanceMetrics.account_id == account_id
        )
        
        if strategy_id:
            query = query.where(PerformanceMetrics.strategy_id == strategy_id)
        
        if period_type:
            query = query.where(PerformanceMetrics.period_type == period_type)
        
        if start_date:
            query = query.where(PerformanceMetrics.start_date >= start_date)
        
        if end_date:
            query = query.where(PerformanceMetrics.end_date <= end_date)
        
        query = query.order_by(desc(PerformanceMetrics.calculation_timestamp))
        
        # Get total count
        count_query = query.with_only_columns(PerformanceMetrics.id)
        total = len((await service.db.execute(count_query)).scalars().all())
        
        # Get paginated results
        query = query.offset(skip).limit(limit)
        result = await service.db.execute(query)
        metrics = result.scalars().all()
        
        return ListResponse(
            items=list(metrics),
            total=total,
            skip=skip,
            limit=limit
        )
        
    except Exception as e:
        logger.error(f"Failed to get performance metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve performance metrics")


@router.post("/trades/{trade_id}/analyze", response_model=TradeAnalysisResponse)
async def analyze_trade(
    trade_id: UUID,
    market_data: Optional[Dict[str, Any]] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Perform comprehensive analysis of a single trade
    
    Args:
        trade_id: Trade identifier
        market_data: Optional market data for context
        
    Returns:
        Detailed trade analysis
    """
    try:
        analysis = await service.analyze_trade(
            trade_id=trade_id,
            market_data=market_data
        )
        
        logger.info(f"Trade analysis completed for trade {trade_id}")
        return analysis
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Trade analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Trade analysis failed")


@router.get("/trades/analysis/{account_id}", response_model=ListResponse[TradeAnalysisResponse])
async def get_trade_analyses(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    classification: Optional[TradeClassification] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get trade analyses for an account/strategy
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy filter
        classification: Optional trade classification filter
        start_date: Optional start date filter
        end_date: Optional end date filter
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        Paginated list of trade analyses
    """
    try:
        query = select(TradeAnalysis).where(
            TradeAnalysis.account_id == account_id
        )
        
        if strategy_id:
            query = query.where(TradeAnalysis.strategy_id == strategy_id)
        
        if classification:
            query = query.where(TradeAnalysis.classification == classification)
        
        if start_date or end_date:
            # Join with Trade table to filter by trade dates
            from app.models.trading import Trade
            query = query.join(Trade, TradeAnalysis.trade_id == Trade.id)
            
            if start_date:
                query = query.where(Trade.close_time >= start_date)
            
            if end_date:
                query = query.where(Trade.close_time <= end_date)
        
        query = query.order_by(desc(TradeAnalysis.analysis_timestamp))
        
        # Get total count
        count_query = query.with_only_columns(TradeAnalysis.id)
        total = len((await service.db.execute(count_query)).scalars().all())
        
        # Get paginated results
        query = query.offset(skip).limit(limit)
        result = await service.db.execute(query)
        analyses = result.scalars().all()
        
        return ListResponse(
            items=list(analyses),
            total=total,
            skip=skip,
            limit=limit
        )
        
    except Exception as e:
        logger.error(f"Failed to get trade analyses: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve trade analyses")


@router.post("/benchmark/compare", response_model=PerformanceComparisonResponse)
async def compare_with_benchmark(
    account_id: UUID,
    benchmark_id: UUID,
    period_type: PerformancePeriod,
    start_date: datetime,
    end_date: datetime,
    strategy_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Compare portfolio/strategy performance with benchmark
    
    Args:
        account_id: Account identifier
        benchmark_id: Benchmark identifier
        period_type: Comparison period
        start_date: Comparison start date
        end_date: Comparison end date
        strategy_id: Optional strategy identifier
        
    Returns:
        Performance comparison results
    """
    try:
        if start_date >= end_date:
            raise ValidationException("Start date must be before end date")
        
        comparison = await service.compare_with_benchmark(
            account_id=account_id,
            benchmark_id=benchmark_id,
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            strategy_id=strategy_id
        )
        
        logger.info(f"Benchmark comparison completed for account {account_id}")
        return comparison
        
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Benchmark comparison failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Benchmark comparison failed")


@router.get("/benchmark/comparisons/{account_id}", response_model=ListResponse[PerformanceComparisonResponse])
async def get_benchmark_comparisons(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    benchmark_id: Optional[UUID] = None,
    period_type: Optional[PerformancePeriod] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get benchmark comparison history for an account/strategy
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy filter
        benchmark_id: Optional benchmark filter
        period_type: Optional period type filter
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        Paginated list of benchmark comparisons
    """
    try:
        query = select(PerformanceComparison).where(
            PerformanceComparison.account_id == account_id
        )
        
        if strategy_id:
            query = query.where(PerformanceComparison.strategy_id == strategy_id)
        
        if benchmark_id:
            query = query.where(PerformanceComparison.benchmark_id == benchmark_id)
        
        if period_type:
            query = query.where(PerformanceComparison.period_type == period_type)
        
        query = query.order_by(desc(PerformanceComparison.comparison_timestamp))
        
        # Get total count
        count_query = query.with_only_columns(PerformanceComparison.id)
        total = len((await service.db.execute(count_query)).scalars().all())
        
        # Get paginated results
        query = query.offset(skip).limit(limit)
        result = await service.db.execute(query)
        comparisons = result.scalars().all()
        
        return ListResponse(
            items=list(comparisons),
            total=total,
            skip=skip,
            limit=limit
        )
        
    except Exception as e:
        logger.error(f"Failed to get benchmark comparisons: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve benchmark comparisons")


@router.post("/attribution/calculate", response_model=PerformanceAttributionResponse)
async def calculate_performance_attribution(
    account_id: UUID,
    period_type: PerformancePeriod,
    start_date: datetime,
    end_date: datetime,
    strategy_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Calculate performance attribution analysis
    
    Args:
        account_id: Account identifier
        period_type: Attribution period
        start_date: Attribution start date
        end_date: Attribution end date
        strategy_id: Optional strategy identifier
        
    Returns:
        Performance attribution analysis
    """
    try:
        if start_date >= end_date:
            raise ValidationException("Start date must be before end date")
        
        attribution = await service.calculate_performance_attribution(
            account_id=account_id,
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            strategy_id=strategy_id
        )
        
        logger.info(f"Performance attribution calculated for account {account_id}")
        return attribution
        
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Performance attribution failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Performance attribution failed")


@router.get("/attribution/{account_id}", response_model=ListResponse[PerformanceAttributionResponse])
async def get_performance_attributions(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    period_type: Optional[PerformancePeriod] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get performance attribution history for an account/strategy
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy filter
        period_type: Optional period type filter
        skip: Number of records to skip
        limit: Maximum number of records to return
        
    Returns:
        Paginated list of performance attributions
    """
    try:
        query = select(PerformanceAttribution).where(
            PerformanceAttribution.account_id == account_id
        )
        
        if strategy_id:
            query = query.where(PerformanceAttribution.strategy_id == strategy_id)
        
        if period_type:
            query = query.where(PerformanceAttribution.period_type == period_type)
        
        query = query.order_by(desc(PerformanceAttribution.attribution_timestamp))
        
        # Get total count
        count_query = query.with_only_columns(PerformanceAttribution.id)
        total = len((await service.db.execute(count_query)).scalars().all())
        
        # Get paginated results
        query = query.offset(skip).limit(limit)
        result = await service.db.execute(query)
        attributions = result.scalars().all()
        
        return ListResponse(
            items=list(attributions),
            total=total,
            skip=skip,
            limit=limit
        )
        
    except Exception as e:
        logger.error(f"Failed to get performance attributions: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve performance attributions")


@router.post("/summary/generate", response_model=PerformanceSummaryResponse)
async def generate_performance_summary(
    account_id: UUID,
    summary_date: Optional[datetime] = None,
    strategy_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Generate performance summary for dashboard display
    
    Args:
        account_id: Account identifier
        summary_date: Summary date (defaults to current date)
        strategy_id: Optional strategy identifier
        
    Returns:
        Performance summary
    """
    try:
        if summary_date is None:
            summary_date = datetime.utcnow()
        
        summary = await service.generate_performance_summary(
            account_id=account_id,
            summary_date=summary_date,
            strategy_id=strategy_id
        )
        
        logger.info(f"Performance summary generated for account {account_id}")
        return summary
        
    except Exception as e:
        logger.error(f"Performance summary generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Performance summary generation failed")


@router.get("/summary/{account_id}", response_model=PerformanceSummaryResponse)
async def get_latest_performance_summary(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get latest performance summary for an account/strategy
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy identifier
        
    Returns:
        Latest performance summary
    """
    try:
        query = select(PerformanceSummary).where(
            PerformanceSummary.account_id == account_id
        )
        
        if strategy_id:
            query = query.where(PerformanceSummary.strategy_id == strategy_id)
        
        query = query.order_by(desc(PerformanceSummary.last_updated)).limit(1)
        result = await service.db.execute(query)
        summary = result.scalar_one_or_none()
        
        if not summary:
            raise TradingSystemException("Performance summary not found")
        
        return summary
        
    except TradingSystemException as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get performance summary: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve performance summary")


@router.get("/dashboard/{account_id}", response_model=PerformanceDashboard)
async def get_performance_dashboard(
    account_id: UUID,
    strategy_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get comprehensive performance dashboard data
    
    Args:
        account_id: Account identifier
        strategy_id: Optional strategy identifier
        
    Returns:
        Performance dashboard with all performance data
    """
    try:
        dashboard = await service.get_performance_dashboard(
            account_id=account_id,
            strategy_id=strategy_id
        )
        
        logger.info(f"Performance dashboard retrieved for account {account_id}")
        return dashboard
        
    except Exception as e:
        logger.error(f"Performance dashboard retrieval failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Performance dashboard retrieval failed")


@router.post("/batch/calculate", response_model=BatchPerformanceStatus)
async def batch_calculate_performance(
    request: BatchPerformanceRequest,
    background_tasks: BackgroundTasks,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Batch calculate performance metrics for multiple accounts/strategies
    
    Args:
        request: Batch calculation request
        background_tasks: Background task manager
        
    Returns:
        Batch processing status
    """
    try:
        # Validate request
        if not request.account_ids:
            raise ValidationException("At least one account ID is required")
        
        if len(request.account_ids) > 100:  # Limit batch size
            raise ValidationException("Batch size cannot exceed 100 accounts")
        
        if request.start_date >= request.end_date:
            raise ValidationException("Start date must be before end date")
        
        # Start background processing
        from uuid import uuid4
        batch_id = uuid4()
        
        async def process_batch():
            """Background task to process batch calculations"""
            try:
                for account_id in request.account_ids:
                    await service.calculate_performance_metrics(
                        account_id=account_id,
                        period_type=request.period_type,
                        start_date=request.start_date,
                        end_date=request.end_date,
                        strategy_id=request.strategy_id,
                        benchmark_id=request.benchmark_id,
                        risk_free_rate=request.risk_free_rate
                    )
                
                logger.info(f"Batch performance calculation completed: {batch_id}")
                
            except Exception as e:
                logger.error(f"Batch performance calculation failed: {batch_id}, {str(e)}")
        
        background_tasks.add_task(process_batch)
        
        return BatchPerformanceStatus(
            batch_id=batch_id,
            status="processing",
            total_accounts=len(request.account_ids),
            processed_accounts=0,
            started_at=datetime.utcnow(),
            estimated_completion=datetime.utcnow() + timedelta(minutes=len(request.account_ids) * 2)
        )
        
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Batch performance calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Batch performance calculation failed")


@router.get("/report/{account_id}", response_model=PerformanceReport)
async def generate_performance_report(
    account_id: UUID,
    period_type: PerformancePeriod,
    start_date: datetime,
    end_date: datetime,
    strategy_id: Optional[UUID] = None,
    include_trades: bool = Query(True, description="Include individual trade analysis"),
    include_attribution: bool = Query(True, description="Include performance attribution"),
    include_benchmark: bool = Query(False, description="Include benchmark comparison"),
    benchmark_id: Optional[UUID] = None,
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Generate comprehensive performance report
    
    Args:
        account_id: Account identifier
        period_type: Report period type
        start_date: Report start date
        end_date: Report end date
        strategy_id: Optional strategy identifier
        include_trades: Include individual trade analysis
        include_attribution: Include performance attribution
        include_benchmark: Include benchmark comparison
        benchmark_id: Benchmark for comparison (required if include_benchmark=True)
        
    Returns:
        Comprehensive performance report
    """
    try:
        if start_date >= end_date:
            raise ValidationException("Start date must be before end date")
        
        if include_benchmark and not benchmark_id:
            raise ValidationException("Benchmark ID is required when including benchmark comparison")
        
        # Get performance metrics
        metrics = await service.calculate_performance_metrics(
            account_id=account_id,
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            strategy_id=strategy_id,
            benchmark_id=benchmark_id if include_benchmark else None
        )
        
        # Get performance summary
        summary = await service.generate_performance_summary(
            account_id=account_id,
            summary_date=end_date,
            strategy_id=strategy_id
        )
        
        # Get trade analyses if requested
        trade_analyses = []
        if include_trades:
            query = select(TradeAnalysis).where(
                TradeAnalysis.account_id == account_id
            )
            if strategy_id:
                query = query.where(TradeAnalysis.strategy_id == strategy_id)
            
            # Join with Trade table to filter by date
            from app.models.trading import Trade
            query = query.join(Trade, TradeAnalysis.trade_id == Trade.id).where(
                and_(
                    Trade.close_time >= start_date,
                    Trade.close_time <= end_date
                )
            )
            
            query = query.order_by(desc(TradeAnalysis.analysis_timestamp)).limit(100)
            result = await service.db.execute(query)
            trade_analyses = list(result.scalars().all())
        
        # Get performance attribution if requested
        attribution = None
        if include_attribution:
            attribution = await service.calculate_performance_attribution(
                account_id=account_id,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                strategy_id=strategy_id
            )
        
        # Get benchmark comparison if requested
        benchmark_comparison = None
        if include_benchmark and benchmark_id:
            benchmark_comparison = await service.compare_with_benchmark(
                account_id=account_id,
                benchmark_id=benchmark_id,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                strategy_id=strategy_id
            )
        
        report = PerformanceReport(
            account_id=account_id,
            strategy_id=strategy_id,
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            performance_metrics=metrics,
            performance_summary=summary,
            trade_analyses=trade_analyses,
            performance_attribution=attribution,
            benchmark_comparison=benchmark_comparison,
            generated_at=datetime.utcnow()
        )
        
        logger.info(f"Performance report generated for account {account_id}")
        return report
        
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Performance report generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Performance report generation failed")


@router.get("/health", response_model=PerformanceHealthResponse)
async def get_performance_health(
    service: PerformanceService = Depends(get_performance_service)
):
    """
    Get performance analytics service health status
    
    Returns:
        Service health information
    """
    try:
        # Check database connectivity
        await service.db.execute(select(1))
        
        # Get service statistics
        metrics_count = len((await service.db.execute(
            select(PerformanceMetrics.id)
        )).scalars().all())
        
        trade_analyses_count = len((await service.db.execute(
            select(TradeAnalysis.id)
        )).scalars().all())
        
        comparisons_count = len((await service.db.execute(
            select(PerformanceComparison.id)
        )).scalars().all())
        
        return PerformanceHealthResponse(
            status="healthy",
            database_connected=True,
            total_performance_metrics=metrics_count,
            total_trade_analyses=trade_analyses_count,
            total_benchmark_comparisons=comparisons_count,
            cache_status="active",
            last_calculation=datetime.utcnow(),
            uptime_seconds=3600  # Placeholder
        )
        
    except Exception as e:
        logger.error(f"Performance health check failed: {str(e)}")
        return PerformanceHealthResponse(
            status="unhealthy",
            database_connected=False,
            total_performance_metrics=0,
            total_trade_analyses=0,
            total_benchmark_comparisons=0,
            cache_status="inactive",
            last_calculation=None,
            uptime_seconds=0
        )


@router.get("/methods", response_model=Dict[str, Any])
async def get_available_methods():
    """
    Get available performance calculation methods and their descriptions
    
    Returns:
        Dictionary of available methods and capabilities
    """
    return {
        "performance_metrics": {
            "description": "Comprehensive performance metrics calculation",
            "capabilities": [
                "Total, annualized, and cumulative returns",
                "Volatility and downside volatility",
                "Sharpe, Sortino, Calmar ratios",
                "Maximum drawdown analysis",
                "Trade statistics and win rates",
                "Risk metrics (VaR, Expected Shortfall)",
                "Beta, alpha, correlation analysis"
            ]
        },
        "trade_analysis": {
            "description": "Individual trade performance analysis",
            "capabilities": [
                "P&L breakdown and attribution",
                "Risk/reward ratio calculation",
                "Maximum adverse/favorable excursion",
                "Holding period analysis",
                "Entry/exit timing efficiency",
                "Market condition impact"
            ]
        },
        "benchmark_comparison": {
            "description": "Portfolio vs benchmark performance comparison",
            "capabilities": [
                "Excess return calculation",
                "Tracking error analysis",
                "Information ratio",
                "Beta and alpha calculation",
                "Correlation analysis",
                "Outperformance statistics"
            ]
        },
        "performance_attribution": {
            "description": "Performance attribution analysis",
            "capabilities": [
                "Asset allocation effects",
                "Security selection effects",
                "Sector and factor attribution",
                "Currency effects",
                "Risk factor attribution",
                "Systematic vs idiosyncratic risk"
            ]
        },
        "supported_periods": [
            "DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY", "CUSTOM"
        ],
        "risk_metrics": [
            "Value at Risk (95%)", "Expected Shortfall", "Skewness", "Kurtosis"
        ],
        "benchmark_types": [
            "MARKET_INDEX", "SECTOR_INDEX", "CUSTOM_PORTFOLIO", "RISK_FREE_RATE"
        ]
    }
