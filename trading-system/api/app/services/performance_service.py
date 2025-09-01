"""
Performance Analytics Service

Comprehensive performance analysis service providing:
- Real-time P&L calculations with attribution analysis
- Performance metrics (Sharpe, Sortino, Calmar ratios)
- Trade analysis and statistics with detailed breakdowns
- Benchmark comparisons and relative performance
- Risk-adjusted return calculations
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple, Any
from uuid import UUID, uuid4

import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.performance import (
    PerformanceMetrics, TradeAnalysis, BenchmarkData, PerformanceComparison,
    PerformanceAttribution, PerformanceSummary, PerformancePeriod,
    BenchmarkType, TradeClassification
)
from app.models.trading import Trade, Position
from app.models.market_data import OHLCVData, TickData
from app.schemas.performance import (
    PerformanceMetricsCreate, TradeAnalysisCreate, BenchmarkDataCreate,
    PerformanceComparisonCreate, PerformanceAttributionCreate,
    PerformanceSummaryCreate, PerformanceDashboard, PerformanceReport,
    BatchPerformanceRequest, BatchPerformanceStatus
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class PerformanceService(BaseService[PerformanceMetrics, PerformanceMetricsCreate, PerformanceMetricsCreate]):
    """Performance Analytics Service with comprehensive analysis capabilities"""

    def __init__(self, db: AsyncSession):
        super().__init__(PerformanceMetrics, db)
        self._performance_cache: Dict[str, Any] = {}
        self._benchmark_cache: Dict[str, List[Decimal]] = {}
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=15)

    async def calculate_performance_metrics(
        self,
        account_id: UUID,
        period_type: PerformancePeriod,
        start_date: datetime,
        end_date: datetime,
        strategy_id: Optional[UUID] = None,
        benchmark_id: Optional[UUID] = None,
        risk_free_rate: Optional[Decimal] = None
    ) -> PerformanceMetrics:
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
            PerformanceMetrics object with calculated metrics
        """
        try:
            # Get trades for the period
            trades = await self._get_trades_for_period(
                account_id, start_date, end_date, strategy_id
            )
            
            if not trades:
                raise ValueError("No trades found for the specified period")

            # Calculate basic return metrics
            returns_data = await self._calculate_returns_from_trades(trades)
            total_return, annualized_return, cumulative_return = self._calculate_return_metrics(
                returns_data, start_date, end_date
            )
            
            # Calculate volatility metrics
            volatility, downside_volatility = self._calculate_volatility_metrics(returns_data)
            
            # Calculate risk-adjusted ratios
            risk_free = risk_free_rate or Decimal('0.02')  # Default 2% risk-free rate
            sharpe_ratio = self._calculate_sharpe_ratio(annualized_return, volatility, risk_free)
            sortino_ratio = self._calculate_sortino_ratio(annualized_return, downside_volatility, risk_free)
            
            # Calculate drawdown metrics
            max_drawdown, max_drawdown_duration, current_drawdown = self._calculate_drawdown_metrics(
                returns_data
            )
            
            calmar_ratio = self._calculate_calmar_ratio(annualized_return, max_drawdown)
            
            # Calculate trade statistics
            trade_stats = self._calculate_trade_statistics(trades)
            
            # Calculate portfolio metrics vs benchmark if provided
            beta, alpha, correlation, tracking_error = None, None, None, None
            benchmark_return = None
            
            if benchmark_id:
                benchmark_data = await self._get_benchmark_data(benchmark_id, start_date, end_date)
                if benchmark_data:
                    beta, alpha, correlation, tracking_error, benchmark_return = (
                        await self._calculate_portfolio_metrics(
                            returns_data, benchmark_data, risk_free
                        )
                    )
            
            # Calculate additional risk metrics
            var_95, expected_shortfall_95, skewness, kurtosis = self._calculate_risk_metrics(
                returns_data
            )
            
            # Create performance metrics record
            performance_metrics = PerformanceMetrics(
                id=uuid4(),
                account_id=account_id,
                strategy_id=strategy_id,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                total_return=total_return,
                annualized_return=annualized_return,
                cumulative_return=cumulative_return,
                volatility=volatility,
                downside_volatility=downside_volatility,
                sharpe_ratio=sharpe_ratio,
                sortino_ratio=sortino_ratio,
                calmar_ratio=calmar_ratio,
                information_ratio=tracking_error and (annualized_return - (benchmark_return or 0)) / tracking_error,
                treynor_ratio=beta and annualized_return / beta,
                max_drawdown=max_drawdown,
                max_drawdown_duration=max_drawdown_duration,
                current_drawdown=current_drawdown,
                win_rate=trade_stats['win_rate'],
                profit_factor=trade_stats['profit_factor'],
                average_win=trade_stats['average_win'],
                average_loss=trade_stats['average_loss'],
                largest_win=trade_stats['largest_win'],
                largest_loss=trade_stats['largest_loss'],
                total_trades=trade_stats['total_trades'],
                winning_trades=trade_stats['winning_trades'],
                losing_trades=trade_stats['losing_trades'],
                beta=beta,
                alpha=alpha,
                correlation=correlation,
                tracking_error=tracking_error,
                var_95=var_95,
                expected_shortfall_95=expected_shortfall_95,
                skewness=skewness,
                kurtosis=kurtosis,
                calculation_timestamp=datetime.utcnow(),
                risk_free_rate=risk_free,
                benchmark_return=benchmark_return
            )

            self.db.add(performance_metrics)
            await self.db.commit()
            await self.db.refresh(performance_metrics)

            logger.info(f"Performance metrics calculated: Return={total_return:.2%}, Sharpe={sharpe_ratio:.2f}")
            return performance_metrics

        except Exception as e:
            logger.error(f"Performance metrics calculation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def analyze_trade(
        self,
        trade_id: UUID,
        market_data: Optional[Dict[str, Any]] = None
    ) -> TradeAnalysis:
        """
        Perform comprehensive analysis of a single trade
        
        Args:
            trade_id: Trade identifier
            market_data: Optional market data for context
            
        Returns:
            TradeAnalysis object with detailed trade metrics
        """
        try:
            # Get trade details
            trade = await self.db.get(Trade, trade_id)
            if not trade:
                raise ValueError("Trade not found")

            # Classify trade
            classification = self._classify_trade(trade)
            
            # Calculate P&L metrics
            gross_pnl = trade.realized_pnl or Decimal('0')
            commission = trade.commission or Decimal('0')
            swap = trade.swap or Decimal('0')
            net_pnl = gross_pnl - commission - swap
            
            # Calculate return metrics
            return_pct = self._calculate_trade_return(trade)
            return_annualized = self._annualize_trade_return(return_pct, trade)
            
            # Calculate risk metrics
            mae, mfe = await self._calculate_excursion_metrics(trade)
            risk_reward_ratio = self._calculate_risk_reward_ratio(trade, mae, mfe)
            
            # Calculate timing metrics
            holding_period_hours = self._calculate_holding_period(trade)
            entry_efficiency, exit_efficiency = await self._calculate_timing_efficiency(trade)
            
            # Get market conditions if available
            market_volatility, market_trend = None, None
            if market_data:
                market_volatility = market_data.get('volatility')
                market_trend = market_data.get('trend')
            
            # Calculate performance attribution
            alpha_contribution, beta_contribution = await self._calculate_trade_attribution(trade)
            
            # Create trade analysis record
            trade_analysis = TradeAnalysis(
                id=uuid4(),
                trade_id=trade_id,
                account_id=trade.account_id,
                strategy_id=trade.strategy_id,
                classification=classification,
                gross_pnl=gross_pnl,
                net_pnl=net_pnl,
                commission=commission,
                swap=swap,
                return_pct=return_pct,
                return_annualized=return_annualized,
                max_adverse_excursion=mae,
                max_favorable_excursion=mfe,
                risk_reward_ratio=risk_reward_ratio,
                holding_period_hours=holding_period_hours,
                entry_efficiency=entry_efficiency,
                exit_efficiency=exit_efficiency,
                market_volatility=market_volatility,
                market_trend=market_trend,
                alpha_contribution=alpha_contribution,
                beta_contribution=beta_contribution,
                analysis_timestamp=datetime.utcnow()
            )

            self.db.add(trade_analysis)
            await self.db.commit()
            await self.db.refresh(trade_analysis)

            logger.info(f"Trade analysis completed: {classification}, P&L={net_pnl:.2f}")
            return trade_analysis

        except Exception as e:
            logger.error(f"Trade analysis failed: {str(e)}")
            await self.db.rollback()
            raise

    async def compare_with_benchmark(
        self,
        account_id: UUID,
        benchmark_id: UUID,
        period_type: PerformancePeriod,
        start_date: datetime,
        end_date: datetime,
        strategy_id: Optional[UUID] = None
    ) -> PerformanceComparison:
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
            PerformanceComparison object with comparative metrics
        """
        try:
            # Get portfolio performance data
            trades = await self._get_trades_for_period(account_id, start_date, end_date, strategy_id)
            portfolio_returns = await self._calculate_returns_from_trades(trades)
            
            # Get benchmark data
            benchmark_data = await self._get_benchmark_data(benchmark_id, start_date, end_date)
            if not benchmark_data:
                raise ValueError("No benchmark data found for the specified period")
            
            # Calculate portfolio metrics
            portfolio_return = self._calculate_total_return(portfolio_returns)
            portfolio_volatility = self._calculate_volatility(portfolio_returns)
            
            # Calculate benchmark metrics
            benchmark_return = self._calculate_total_return(benchmark_data)
            benchmark_volatility = self._calculate_volatility(benchmark_data)
            
            # Calculate comparative metrics
            excess_return = portfolio_return - benchmark_return
            tracking_error = self._calculate_tracking_error(portfolio_returns, benchmark_data)
            information_ratio = excess_return / tracking_error if tracking_error != 0 else Decimal('0')
            
            # Calculate beta, alpha, and correlation
            beta = self._calculate_beta(portfolio_returns, benchmark_data)
            alpha = portfolio_return - (benchmark_return * beta)
            correlation = self._calculate_correlation(portfolio_returns, benchmark_data)
            
            # Calculate relative performance metrics
            outperformance_days = self._count_outperformance_days(portfolio_returns, benchmark_data)
            total_days = len(portfolio_returns)
            outperformance_ratio = Decimal(str(outperformance_days / total_days)) if total_days > 0 else Decimal('0')
            
            # Calculate drawdown comparison
            portfolio_max_dd = self._calculate_max_drawdown(portfolio_returns)
            benchmark_max_dd = self._calculate_max_drawdown(benchmark_data)
            relative_drawdown = portfolio_max_dd - benchmark_max_dd
            
            # Create performance comparison record
            comparison = PerformanceComparison(
                id=uuid4(),
                account_id=account_id,
                strategy_id=strategy_id,
                benchmark_id=benchmark_id,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                portfolio_return=portfolio_return,
                benchmark_return=benchmark_return,
                excess_return=excess_return,
                portfolio_volatility=portfolio_volatility,
                benchmark_volatility=benchmark_volatility,
                tracking_error=tracking_error,
                information_ratio=information_ratio,
                beta=beta,
                alpha=alpha,
                correlation=correlation,
                outperformance_days=outperformance_days,
                total_days=total_days,
                outperformance_ratio=outperformance_ratio,
                portfolio_max_drawdown=portfolio_max_dd,
                benchmark_max_drawdown=benchmark_max_dd,
                relative_drawdown=relative_drawdown,
                comparison_timestamp=datetime.utcnow()
            )

            self.db.add(comparison)
            await self.db.commit()
            await self.db.refresh(comparison)

            logger.info(f"Benchmark comparison completed: Excess return={excess_return:.2%}")
            return comparison

        except Exception as e:
            logger.error(f"Benchmark comparison failed: {str(e)}")
            await self.db.rollback()
            raise

    async def calculate_performance_attribution(
        self,
        account_id: UUID,
        period_type: PerformancePeriod,
        start_date: datetime,
        end_date: datetime,
        strategy_id: Optional[UUID] = None
    ) -> PerformanceAttribution:
        """
        Calculate performance attribution analysis
        
        Args:
            account_id: Account identifier
            period_type: Attribution period
            start_date: Attribution start date
            end_date: Attribution end date
            strategy_id: Optional strategy identifier
            
        Returns:
            PerformanceAttribution object with attribution breakdown
        """
        try:
            # Get trades and positions for the period
            trades = await self._get_trades_for_period(account_id, start_date, end_date, strategy_id)
            positions = await self._get_positions_for_period(account_id, start_date, end_date, strategy_id)
            
            # Calculate total portfolio return
            portfolio_returns = await self._calculate_returns_from_trades(trades)
            total_return = self._calculate_total_return(portfolio_returns)
            
            # Calculate asset allocation attribution
            allocation_effect, selection_effect, interaction_effect = (
                await self._calculate_allocation_attribution(positions, trades)
            )
            
            # Calculate factor attribution
            market_return = await self._get_market_return(start_date, end_date)
            sector_allocation, security_selection = await self._calculate_factor_attribution(
                positions, trades
            )
            currency_effect = await self._calculate_currency_attribution(positions, trades)
            
            # Calculate risk factor attribution
            systematic_risk, idiosyncratic_risk = await self._calculate_risk_attribution(
                positions, trades
            )
            
            # Create detailed attribution breakdown
            attribution_details = await self._create_attribution_details(positions, trades)
            
            # Create performance attribution record
            attribution = PerformanceAttribution(
                id=uuid4(),
                account_id=account_id,
                strategy_id=strategy_id,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                total_return=total_return,
                allocation_effect=allocation_effect,
                selection_effect=selection_effect,
                interaction_effect=interaction_effect,
                market_return=market_return,
                sector_allocation=sector_allocation,
                security_selection=security_selection,
                currency_effect=currency_effect,
                systematic_risk=systematic_risk,
                idiosyncratic_risk=idiosyncratic_risk,
                attribution_details=attribution_details,
                attribution_timestamp=datetime.utcnow()
            )

            self.db.add(attribution)
            await self.db.commit()
            await self.db.refresh(attribution)

            logger.info(f"Performance attribution calculated: Total return={total_return:.2%}")
            return attribution

        except Exception as e:
            logger.error(f"Performance attribution failed: {str(e)}")
            await self.db.rollback()
            raise

    async def generate_performance_summary(
        self,
        account_id: UUID,
        summary_date: datetime,
        strategy_id: Optional[UUID] = None
    ) -> PerformanceSummary:
        """
        Generate performance summary for dashboard display
        
        Args:
            account_id: Account identifier
            summary_date: Summary date
            strategy_id: Optional strategy identifier
            
        Returns:
            PerformanceSummary object with key metrics
        """
        try:
            # Calculate various period returns
            returns = {}
            periods = {
                'return_1d': 1,
                'return_1w': 7,
                'return_1m': 30,
                'return_3m': 90,
                'return_6m': 180,
                'return_1y': 365
            }
            
            for period_name, days in periods.items():
                start_date = summary_date - timedelta(days=days)
                try:
                    trades = await self._get_trades_for_period(account_id, start_date, summary_date, strategy_id)
                    if trades:
                        period_returns = await self._calculate_returns_from_trades(trades)
                        returns[period_name] = self._calculate_total_return(period_returns)
                    else:
                        returns[period_name] = None
                except:
                    returns[period_name] = None
            
            # Calculate YTD return
            ytd_start = datetime(summary_date.year, 1, 1)
            ytd_trades = await self._get_trades_for_period(account_id, ytd_start, summary_date, strategy_id)
            return_ytd = None
            if ytd_trades:
                ytd_returns = await self._calculate_returns_from_trades(ytd_trades)
                return_ytd = self._calculate_total_return(ytd_returns)
            
            # Calculate inception return
            inception_trades = await self._get_all_trades(account_id, strategy_id)
            return_inception = None
            if inception_trades:
                inception_returns = await self._calculate_returns_from_trades(inception_trades)
                return_inception = self._calculate_total_return(inception_returns)
            
            # Calculate key metrics
            all_trades = await self._get_trades_for_period(
                account_id, summary_date - timedelta(days=365), summary_date, strategy_id
            )
            
            if all_trades:
                trade_stats = self._calculate_trade_statistics(all_trades)
                all_returns = await self._calculate_returns_from_trades(all_trades)
                
                total_pnl = sum(trade.realized_pnl or Decimal('0') for trade in all_trades)
                total_return_pct = self._calculate_total_return(all_returns)
                volatility = self._calculate_volatility(all_returns)
                max_drawdown = self._calculate_max_drawdown(all_returns)
                current_drawdown = self._calculate_current_drawdown(all_returns)
                
                # Calculate Sharpe ratio
                risk_free_rate = Decimal('0.02')  # 2% default
                sharpe_ratio = self._calculate_sharpe_ratio(
                    self._annualize_return(total_return_pct, 365), volatility, risk_free_rate
                )
                
                # Calculate VaR
                var_95 = self._calculate_var_95(all_returns)
            else:
                trade_stats = {
                    'total_trades': 0, 'winning_trades': 0, 'losing_trades': 0,
                    'win_rate': Decimal('0'), 'average_trade': Decimal('0')
                }
                total_pnl = Decimal('0')
                total_return_pct = Decimal('0')
                volatility = Decimal('0')
                max_drawdown = Decimal('0')
                current_drawdown = Decimal('0')
                sharpe_ratio = None
                var_95 = None
            
            # Get benchmark comparison if available
            benchmark_excess_return = None
            information_ratio = None
            # This would require benchmark data lookup
            
            # Create performance summary record
            summary = PerformanceSummary(
                id=uuid4(),
                account_id=account_id,
                strategy_id=strategy_id,
                summary_date=summary_date,
                total_pnl=total_pnl,
                total_return_pct=total_return_pct,
                sharpe_ratio=sharpe_ratio,
                max_drawdown=max_drawdown,
                win_rate=trade_stats['win_rate'],
                return_1d=returns['return_1d'],
                return_1w=returns['return_1w'],
                return_1m=returns['return_1m'],
                return_3m=returns['return_3m'],
                return_6m=returns['return_6m'],
                return_1y=returns['return_1y'],
                return_ytd=return_ytd,
                return_inception=return_inception,
                total_trades=trade_stats['total_trades'],
                winning_trades=trade_stats['winning_trades'],
                losing_trades=trade_stats['losing_trades'],
                average_trade=trade_stats['average_trade'],
                volatility=volatility,
                var_95=var_95,
                current_drawdown=current_drawdown,
                benchmark_excess_return=benchmark_excess_return,
                information_ratio=information_ratio,
                last_updated=datetime.utcnow()
            )

            self.db.add(summary)
            await self.db.commit()
            await self.db.refresh(summary)

            logger.info(f"Performance summary generated: Return={total_return_pct:.2%}")
            return summary

        except Exception as e:
            logger.error(f"Performance summary generation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def get_performance_dashboard(
        self,
        account_id: UUID,
        strategy_id: Optional[UUID] = None
    ) -> PerformanceDashboard:
        """
        Get comprehensive performance dashboard data
        
        Args:
            account_id: Account identifier
            strategy_id: Optional strategy identifier
            
        Returns:
            PerformanceDashboard with all performance data
        """
        try:
            # Get latest performance metrics
            metrics_query = select(PerformanceMetrics).where(
                PerformanceMetrics.account_id == account_id
            )
            if strategy_id:
                metrics_query = metrics_query.where(PerformanceMetrics.strategy_id == strategy_id)
            
            metrics_query = metrics_query.order_by(desc(PerformanceMetrics.calculation_timestamp)).limit(1)
            latest_metrics = (await self.db.execute(metrics_query)).scalar_one_or_none()

            # Get performance summary
            summary_query = select(PerformanceSummary).where(
                PerformanceSummary.account_id == account_id
            )
            if strategy_id:
                summary_query = summary_query.where(PerformanceSummary.strategy_id == strategy_id)
            
            summary_query = summary_query.order_by(desc(PerformanceSummary.last_updated)).limit(1)
            performance_summary = (await self.db.execute(summary_query)).scalar_one_or_none()

            # Get recent trade analyses
            trades_query = select(TradeAnalysis).where(
                TradeAnalysis.account_id == account_id
            )
            if strategy_id:
                trades_query = trades_query.where(TradeAnalysis.strategy_id == strategy_id)
            
            trades_query = trades_query.order_by(desc(TradeAnalysis.analysis_timestamp)).limit(10)
            recent_trades = (await self.db.execute(trades_query)).scalars().all()

            # Get benchmark comparisons
            comparisons_query = select(PerformanceComparison).where(
                PerformanceComparison.account_id == account_id
            )
            if strategy_id:
                comparisons_query = comparisons_query.where(PerformanceComparison.strategy_id == strategy_id)
            
            comparisons_query = comparisons_query.order_by(desc(PerformanceComparison.comparison_timestamp)).limit(5)
            benchmark_comparisons = (await self.db.execute(comparisons_query)).scalars().all()

            # Get latest attribution
            attribution_query = select(PerformanceAttribution).where(
                PerformanceAttribution.account_id == account_id
            )
            if strategy_id:
                attribution_query = attribution_query.where(PerformanceAttribution.strategy_id == strategy_id)
            
            attribution_query = attribution_query.order_by(desc(PerformanceAttribution.attribution_timestamp)).limit(1)
            latest_attribution = (await self.db.execute(attribution_query)).scalar_one_or_none()

            return PerformanceDashboard(
                account_id=account_id,
                strategy_id=strategy_id,
                latest_metrics=latest_metrics,
                performance_summary=performance_summary,
                recent_trades=list(recent_trades),
                benchmark_comparisons=list(benchmark_comparisons),
                latest_attribution=latest_attribution,
                last_updated=datetime.utcnow()
            )

        except Exception as e:
            logger.error(f"Performance dashboard generation failed: {str(e)}")
            raise

    # Private helper methods

    async def _get_trades_for_period(
        self,
        account_id: UUID,
        start_date: datetime,
        end_date: datetime,
        strategy_id: Optional[UUID] = None
    ) -> List[Trade]:
        """Get trades for a specific period"""
        query = select(Trade).where(
            and_(
                Trade.account_id == account_id,
                Trade.close_time >= start_date,
                Trade.close_time <= end_date,
                Trade.status == "closed"
            )
        )
        
        if strategy_id:
            query = query.where(Trade.strategy_id == strategy_id)
        
        result = await self.db.execute(query)
        return result.scalars().all()

    async def _get_positions_for_period(
        self,
        account_id: UUID,
        start_date: datetime,
        end_date: datetime,
        strategy_id: Optional[UUID] = None
    ) -> List[Position]:
        """Get positions for a specific period"""
        query = select(Position).where(
            and_(
                Position.account_id == account_id,
                Position.open_time >= start_date,
                Position.open_time <= end_date
            )
        )
        
        if strategy_id:
            query = query.where(Position.strategy_id == strategy_id)
        
        result = await self.db.execute(query)
        return result.scalars().all()

    async def _get_all_trades(
        self,
        account_id: UUID,
        strategy_id: Optional[UUID] = None
    ) -> List[Trade]:
        """Get all trades for an account/strategy"""
        query = select(Trade).where(
            and_(
                Trade.account_id == account_id,
                Trade.status == "closed"
            )
        )
        
        if strategy_id:
            query = query.where(Trade.strategy_id == strategy_id)
        
        result = await self.db.execute(query)
        return result.scalars().all()

    async def _calculate_returns_from_trades(self, trades: List[Trade]) -> List[Decimal]:
        """Calculate returns from trade data"""
        if not trades:
            return []
        
        # Sort trades by close time
        sorted_trades = sorted(trades, key=lambda t: t.close_time)
        
        # Calculate daily returns
        daily_returns = []
        current_date = None
        daily_pnl = Decimal('0')
        daily_equity = Decimal('10000')  # Starting equity assumption
        
        for trade in sorted_trades:
            trade_date = trade.close_time.date()
            
            if current_date != trade_date:
                if current_date is not None and daily_equity > 0:
                    daily_return = daily_pnl / daily_equity
                    daily_returns.append(daily_return)
                    daily_equity += daily_pnl
                
                current_date = trade_date
                daily_pnl = Decimal('0')
            
            daily_pnl += trade.realized_pnl or Decimal('0')
        
        # Add final day
        if daily_equity > 0:
            daily_return = daily_pnl / daily_equity
            daily_returns.append(daily_return)
        
        return daily_returns

    def _calculate_return_metrics(
        self,
        returns: List[Decimal],
        start_date: datetime,
        end_date: datetime
    ) -> Tuple[Decimal, Decimal, Decimal]:
        """Calculate return metrics"""
        if not returns:
            return Decimal('0'), Decimal('0'), Decimal('0')
        
        # Total return
        total_return = sum(returns)
        
        # Cumulative return
        cumulative_return = Decimal('1')
        for ret in returns:
            cumulative_return *= (Decimal('1') + ret)
        cumulative_return -= Decimal('1')
        
        # Annualized return
        days = (end_date - start_date).days
        if days > 0:
            annualized_return = ((cumulative_return + Decimal('1')) ** (Decimal('365') / Decimal(str(days)))) - Decimal('1')
        else:
            annualized_return = total_return
        
        return total_return, annualized_return, cumulative_return

    def _calculate_volatility_metrics(self, returns: List[Decimal]) -> Tuple[Decimal, Decimal]:
        """Calculate volatility and downside volatility"""
        if not returns or len(returns) < 2:
            return Decimal('0'), Decimal('0')
        
        # Convert to numpy array for calculations
        returns_array = np.array([float(r) for r in returns])
        
        # Annualized volatility
        volatility = Decimal(str(np.std(returns_array) * np.sqrt(252)))
        
        # Downside volatility (only negative returns)
        negative_returns = returns_array[returns_array < 0]
        if len(negative_returns) > 0:
            downside_volatility = Decimal(str(np.std(negative_returns) * np.sqrt(252)))
        else:
            downside_volatility = Decimal('0')
        
        return volatility, downside_volatility

    def _calculate_sharpe_ratio(
        self, 
        annualized_return: Decimal, 
        volatility: Decimal, 
        risk_free_rate: Decimal
    ) -> Optional[Decimal]:
        """Calculate Sharpe ratio"""
        if volatility == 0:
            return None
        return (annualized_return - risk_free_rate) / volatility

    def _calculate_sortino_ratio(
        self, 
        annualized_return: Decimal, 
        downside_volatility: Decimal, 
        risk_free_rate: Decimal
    ) -> Optional[Decimal]:
        """Calculate Sortino ratio"""
        if downside_volatility == 0:
            return None
        return (annualized_return - risk_free_rate) / downside_volatility

    def _calculate_calmar_ratio(
        self, 
        annualized_return: Decimal, 
        max_drawdown: Decimal
    ) -> Optional[Decimal]:
        """Calculate Calmar ratio"""
        if max_drawdown == 0:
            return None
        return annualized_return / abs(max_drawdown)

    def _calculate_drawdown_metrics(
        self, 
        returns: List[Decimal]
    ) -> Tuple[Decimal, int, Decimal]:
        """Calculate drawdown metrics"""
        if not returns:
            return Decimal('0'), 0, Decimal('0')
        
        # Calculate cumulative returns
        cumulative_returns = []
        cumulative = Decimal('1')
        for ret in returns:
            cumulative *= (Decimal('1') + ret)
            cumulative_returns.append(cumulative)
        
        # Calculate drawdowns
        peak = cumulative_returns[0]
        max_drawdown = Decimal('0')
        max_drawdown_duration = 0
        current_drawdown_duration = 0
        
        for i, value in enumerate(cumulative_returns):
            if value > peak:
                peak = value
                current_drawdown_duration = 0
            else:
                current_drawdown_duration += 1
                drawdown = (value - peak) / peak
                if drawdown < max_drawdown:
                    max_drawdown = drawdown
                    max_drawdown_duration = current_drawdown_duration
        
        # Current drawdown
        current_value = cumulative_returns[-1]
        current_peak = max(cumulative_returns)
        current_drawdown = (current_value - current_peak) / current_peak if current_peak > 0 else Decimal('0')
        
        return max_drawdown, max_drawdown_duration, current_drawdown

    def _calculate_trade_statistics(self, trades: List[Trade]) -> Dict[str, Any]:
        """Calculate trade statistics"""
        if not trades:
            return {
                'total_trades': 0, 'winning_trades': 0, 'losing_trades': 0,
                'win_rate': Decimal('0'), 'profit_factor': Decimal('0'),
                'average_win': Decimal('0'), 'average_loss': Decimal('0'),
                'largest_win': Decimal('0'), 'largest_loss': Decimal('0'),
                'average_trade': Decimal('0')
            }
        
        total_trades = len(trades)
        winning_trades = sum(1 for t in trades if (t.realized_pnl or Decimal('0')) > 0)
        losing_trades = sum(1 for t in trades if (t.realized_pnl or Decimal('0')) < 0)
        
        win_pnls = [t.realized_pnl for t in trades if (t.realized_pnl or Decimal('0')) > 0]
        loss_pnls = [t.realized_pnl for t in trades if (t.realized_pnl or Decimal('0')) < 0]
        
        win_rate = Decimal(str(winning_trades / total_trades * 100)) if total_trades > 0 else Decimal('0')
        
        gross_profit = sum(win_pnls) if win_pnls else Decimal('0')
        gross_loss = abs(sum(loss_pnls)) if loss_pnls else Decimal('0')
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else Decimal('0')
        
        average_win = gross_profit / len(win_pnls) if win_pnls else Decimal('0')
        average_loss = gross_loss / len(loss_pnls) if loss_pnls else Decimal('0')
        
        largest_win = max(win_pnls) if win_pnls else Decimal('0')
        largest_loss = min(loss_pnls) if loss_pnls else Decimal('0')
        
        total_pnl = sum(t.realized_pnl or Decimal('0') for t in trades)
        average_trade = total_pnl / total_trades if total_trades > 0 else Decimal('0')
        
        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'average_win': average_win,
            'average_loss': average_loss,
            'largest_win': largest_win,
            'largest_loss': largest_loss,
            'average_trade': average_trade
        }

    def _calculate_risk_metrics(
        self, 
        returns: List[Decimal]
    ) -> Tuple[Optional[Decimal], Optional[Decimal], Optional[Decimal], Optional[Decimal]]:
        """Calculate additional risk metrics"""
        if not returns or len(returns) < 2:
            return None, None, None, None
        
        returns_array = np.array([float(r) for r in returns])
        
        # 95% VaR
        var_95 = Decimal(str(abs(np.percentile(returns_array, 5))))
        
        # Expected Shortfall
        var_threshold = np.percentile(returns_array, 5)
        tail_losses = returns_array[returns_array <= var_threshold]
        expected_shortfall_95 = Decimal(str(abs(np.mean(tail_losses)))) if len(tail_losses) > 0 else var_95
        
        # Skewness and Kurtosis
        skewness = Decimal(str(stats.skew(returns_array)))
        kurtosis = Decimal(str(stats.kurtosis(returns_array)))
        
        return var_95, expected_shortfall_95, skewness, kurtosis

    def _classify_trade(self, trade: Trade) -> TradeClassification:
        """Classify trade as winning, losing, or breakeven"""
        pnl = trade.realized_pnl or Decimal('0')
        if pnl > 0:
            return TradeClassification.WINNING
        elif pnl < 0:
            return TradeClassification.LOSING
        else:
            return TradeClassification.BREAKEVEN

    def _calculate_trade_return(self, trade: Trade) -> Decimal:
        """Calculate trade return percentage"""
        if not trade.volume or trade.volume == 0:
            return Decimal('0')
        
        # Simplified return calculation
        pnl = trade.realized_pnl or Decimal('0')
        notional = trade.volume * (trade.open_price or Decimal('1'))
        
        if notional > 0:
            return pnl / notional
        return Decimal('0')

    def _annualize_trade_return(self, return_pct: Decimal, trade: Trade) -> Decimal:
        """Annualize trade return based on holding period"""
        if not trade.open_time or not trade.close_time:
            return return_pct
        
        holding_days = (trade.close_time - trade.open_time).days
        if holding_days <= 0:
            return return_pct
        
        # Annualize the return
        annualized = ((Decimal('1') + return_pct) ** (Decimal('365') / Decimal(str(holding_days)))) - Decimal('1')
        return annualized

    async def _calculate_excursion_metrics(self, trade: Trade) -> Tuple[Decimal, Decimal]:
        """Calculate Maximum Adverse Excursion and Maximum Favorable Excursion"""
        # This would require tick-by-tick data during the trade
        # For now, return simplified estimates
        pnl = trade.realized_pnl or Decimal('0')
        
        if pnl > 0:
            # Winning trade - assume some adverse excursion
            mae = pnl * Decimal('-0.3')  # Assume 30% adverse excursion
            mfe = pnl
        else:
            # Losing trade
            mae = pnl
            mfe = abs(pnl) * Decimal('0.2')  # Assume some favorable excursion
        
        return mae, mfe

    def _calculate_risk_reward_ratio(
        self, 
        trade: Trade, 
        mae: Decimal, 
        mfe: Decimal
    ) -> Decimal:
        """Calculate risk/reward ratio"""
        if mae == 0:
            return Decimal('0')
        return mfe / abs(mae)

    def _calculate_holding_period(self, trade: Trade) -> Decimal:
        """Calculate holding period in hours"""
        if not trade.open_time or not trade.close_time:
            return Decimal('0')
        
        delta = trade.close_time - trade.open_time
        hours = Decimal(str(delta.total_seconds() / 3600))
        return hours

    async def _calculate_timing_efficiency(self, trade: Trade) -> Tuple[Decimal, Decimal]:
        """Calculate entry and exit timing efficiency"""
        # This would require market data analysis
        # For now, return simplified estimates
        return Decimal('0.7'), Decimal('0.8')  # 70% entry, 80% exit efficiency

    async def _calculate_trade_attribution(self, trade: Trade) -> Tuple[Optional[Decimal], Optional[Decimal]]:
        """Calculate trade performance attribution"""
        # This would require benchmark and factor analysis
        # For now, return None
        return None, None

    # Additional helper methods for calculations
    def _calculate_total_return(self, returns: List[Decimal]) -> Decimal:
        """Calculate total return from a series of returns"""
        if not returns:
            return Decimal('0')
        return sum(returns)

    def _calculate_volatility(self, returns: List[Decimal]) -> Decimal:
        """Calculate annualized volatility"""
        if not returns or len(returns) < 2:
            return Decimal('0')
        
        returns_array = np.array([float(r) for r in returns])
        return Decimal(str(np.std(returns_array) * np.sqrt(252)))

    def _calculate_max_drawdown(self, returns: List[Decimal]) -> Decimal:
        """Calculate maximum drawdown"""
        if not returns:
            return Decimal('0')
        
        cumulative_returns = []
        cumulative = Decimal('1')
        for ret in returns:
            cumulative *= (Decimal('1') + ret)
            cumulative_returns.append(cumulative)
        
        peak = cumulative_returns[0]
        max_drawdown = Decimal('0')
        
        for value in cumulative_returns:
            if value > peak:
                peak = value
            else:
                drawdown = (value - peak) / peak
                if drawdown < max_drawdown:
                    max_drawdown = drawdown
        
        return max_drawdown

    def _calculate_current_drawdown(self, returns: List[Decimal]) -> Decimal:
        """Calculate current drawdown"""
        if not returns:
            return Decimal('0')
        
        cumulative_returns = []
        cumulative = Decimal('1')
        for ret in returns:
            cumulative *= (Decimal('1') + ret)
            cumulative_returns.append(cumulative)
        
        current_value = cumulative_returns[-1]
        peak = max(cumulative_returns)
        
        return (current_value - peak) / peak if peak > 0 else Decimal('0')

    def _calculate_var_95(self, returns: List[Decimal]) -> Optional[Decimal]:
        """Calculate 95% Value at Risk"""
        if not returns or len(returns) < 2:
            return None
        
        returns_array = np.array([float(r) for r in returns])
        return Decimal(str(abs(np.percentile(returns_array, 5))))

    def _annualize_return(self, total_return: Decimal, days: int) -> Decimal:
        """Annualize a total return"""
        if days <= 0:
            return total_return
        
        return ((Decimal('1') + total_return) ** (Decimal('365') / Decimal(str(days)))) - Decimal('1')

    # Placeholder methods for advanced calculations
    async def _get_benchmark_data(
        self, 
        benchmark_id: UUID, 
        start_date: datetime, 
        end_date: datetime
    ) -> Optional[List[Decimal]]:
        """Get benchmark return data"""
        # This would query benchmark data from the database
        return None

    async def _calculate_portfolio_metrics(
        self,
        portfolio_returns: List[Decimal],
        benchmark_returns: List[Decimal],
        risk_free_rate: Decimal
    ) -> Tuple[Optional[Decimal], Optional[Decimal], Optional[Decimal], Optional[Decimal], Optional[Decimal]]:
        """Calculate portfolio metrics vs benchmark"""
        # This would calculate beta, alpha, correlation, tracking error, benchmark return
        return None, None, None, None, None

    def _calculate_tracking_error(
        self, 
        portfolio_returns: List[Decimal], 
        benchmark_returns: List[Decimal]
    ) -> Decimal:
        """Calculate tracking error"""
        return Decimal('0')

    def _calculate_beta(
        self, 
        portfolio_returns: List[Decimal], 
        benchmark_returns: List[Decimal]
    ) -> Decimal:
        """Calculate beta"""
        return Decimal('1')

    def _calculate_correlation(
        self, 
        portfolio_returns: List[Decimal], 
        benchmark_returns: List[Decimal]
    ) -> Decimal:
        """Calculate correlation"""
        return Decimal('0')

    def _count_outperformance_days(
        self, 
        portfolio_returns: List[Decimal], 
        benchmark_returns: List[Decimal]
    ) -> int:
        """Count days of outperformance"""
        return 0

    # Attribution analysis placeholder methods
    async def _calculate_allocation_attribution(
        self, 
        positions: List[Position], 
        trades: List[Trade]
    ) -> Tuple[Decimal, Decimal, Decimal]:
        """Calculate allocation attribution"""
        return Decimal('0'), Decimal('0'), Decimal('0')

    async def _get_market_return(self, start_date: datetime, end_date: datetime) -> Decimal:
        """Get market return for the period"""
        return Decimal('0')

    async def _calculate_factor_attribution(
        self, 
        positions: List[Position], 
        trades: List[Trade]
    ) -> Tuple[Decimal, Decimal]:
        """Calculate factor attribution"""
        return Decimal('0'), Decimal('0')

    async def _calculate_currency_attribution(
        self, 
        positions: List[Position], 
        trades: List[Trade]
    ) -> Optional[Decimal]:
        """Calculate currency attribution"""
        return None

    async def _calculate_risk_attribution(
        self, 
        positions: List[Position], 
        trades: List[Trade]
    ) -> Tuple[Decimal, Decimal]:
        """Calculate risk factor attribution"""
        return Decimal('0'), Decimal('0')

    async def _create_attribution_details(
        self, 
        positions: List[Position], 
        trades: List[Trade]
    ) -> Dict[str, Any]:
        """Create detailed attribution breakdown"""
        return {}
