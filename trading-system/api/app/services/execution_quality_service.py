"""
Execution Quality Service for Real-World Trading Operations.
Provides slippage analysis, execution quality monitoring, and venue performance tracking.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
import statistics
import logging
from decimal import Decimal

from app.models.execution_quality import (
    TradeExecution, SlippageAnalysis, ExecutionBenchmark, ExecutionAlert,
    VenuePerformance, ExecutionCostAnalysis,
    ExecutionVenue, ExecutionQuality, OrderType
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class ExecutionQualityService(BaseService):
    """Service for monitoring execution quality and slippage analysis."""
    
    def __init__(self):
        super().__init__()
        self._pip_values = {
            # Major pairs - 4 decimal places, pip = 0.0001
            'EURUSD': 0.0001, 'GBPUSD': 0.0001, 'AUDUSD': 0.0001, 'NZDUSD': 0.0001,
            'USDCAD': 0.0001, 'USDCHF': 0.0001,
            # JPY pairs - 2 decimal places, pip = 0.01
            'USDJPY': 0.01, 'EURJPY': 0.01, 'GBPJPY': 0.01, 'AUDJPY': 0.01,
            'CADJPY': 0.01, 'CHFJPY': 0.01, 'NZDJPY': 0.01,
            # Default pip value
            'DEFAULT': 0.0001
        }
    
    async def record_trade_execution(
        self,
        session: AsyncSession,
        execution_data: Dict[str, Any]
    ) -> TradeExecution:
        """
        Record a trade execution with detailed metrics.
        
        Args:
            session: Database session
            execution_data: Execution details including prices, timing, etc.
            
        Returns:
            TradeExecution record
        """
        try:
            # Calculate slippage metrics
            slippage_metrics = await self._calculate_slippage_metrics(execution_data)
            
            # Determine execution quality
            execution_quality = await self._determine_execution_quality(
                slippage_metrics['slippage_pips']
            )
            
            # Calculate execution costs
            cost_metrics = await self._calculate_execution_costs(execution_data)
            
            # Create execution record
            execution = TradeExecution(
                trade_id=execution_data['trade_id'],
                account_id=execution_data['account_id'],
                symbol=execution_data['symbol'],
                order_type=OrderType(execution_data['order_type']),
                side=execution_data['side'],
                volume=Decimal(str(execution_data['volume'])),
                
                # Price information
                requested_price=Decimal(str(execution_data.get('requested_price', 0))) if execution_data.get('requested_price') else None,
                executed_price=Decimal(str(execution_data['executed_price'])),
                market_price_at_request=Decimal(str(execution_data['market_price_at_request'])),
                market_price_at_execution=Decimal(str(execution_data['market_price_at_execution'])),
                
                # Slippage calculations
                price_slippage=slippage_metrics['price_slippage'],
                market_slippage=slippage_metrics['market_slippage'],
                slippage_pips=slippage_metrics['slippage_pips'],
                slippage_bps=slippage_metrics['slippage_bps'],
                
                # Timing
                order_timestamp=execution_data['order_timestamp'],
                execution_timestamp=execution_data['execution_timestamp'],
                execution_latency_ms=execution_data['execution_latency_ms'],
                
                # Venue and quality
                execution_venue=ExecutionVenue(execution_data['execution_venue']),
                execution_quality=execution_quality,
                
                # Market conditions
                bid_price=Decimal(str(execution_data.get('bid_price', 0))) if execution_data.get('bid_price') else None,
                ask_price=Decimal(str(execution_data.get('ask_price', 0))) if execution_data.get('ask_price') else None,
                spread=Decimal(str(execution_data.get('spread', 0))) if execution_data.get('spread') else None,
                market_volatility=Decimal(str(execution_data.get('market_volatility', 0))) if execution_data.get('market_volatility') else None,
                
                # Costs
                commission=Decimal(str(execution_data.get('commission', 0))),
                swap=Decimal(str(execution_data.get('swap', 0))),
                total_cost=cost_metrics['total_cost'],
                
                # Quality metrics
                fill_ratio=Decimal(str(execution_data.get('fill_ratio', 1.0))),
                reject_count=execution_data.get('reject_count', 0),
                requote_count=execution_data.get('requote_count', 0),
                
                execution_metadata=execution_data.get('metadata', {})
            )
            
            session.add(execution)
            await session.flush()
            
            # Check for execution alerts
            await self._check_execution_alerts(session, execution)
            
            # Update venue performance metrics (async)
            await self._update_venue_performance(session, execution)
            
            return execution
            
        except Exception as e:
            logger.error(f"Error recording trade execution: {str(e)}")
            raise
    
    async def analyze_slippage(
        self,
        session: AsyncSession,
        symbol: str,
        account_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> SlippageAnalysis:
        """
        Perform detailed slippage analysis for a symbol/account.
        
        Args:
            session: Database session
            symbol: Trading symbol
            account_id: Optional account filter
            start_date: Analysis start date
            end_date: Analysis end date
            
        Returns:
            SlippageAnalysis record
        """
        try:
            if not start_date:
                start_date = datetime.utcnow() - timedelta(days=30)
            if not end_date:
                end_date = datetime.utcnow()
            
            # Build query for executions
            query = select(TradeExecution).where(
                and_(
                    TradeExecution.symbol == symbol,
                    TradeExecution.execution_timestamp >= start_date,
                    TradeExecution.execution_timestamp <= end_date
                )
            )
            
            if account_id:
                query = query.where(TradeExecution.account_id == account_id)
            
            result = await session.execute(query)
            executions = result.scalars().all()
            
            if not executions:
                raise ValueError(f"No executions found for analysis: {symbol}")
            
            # Calculate slippage statistics
            slippage_pips = [float(exec.slippage_pips) for exec in executions]
            
            analysis = SlippageAnalysis(
                execution_id=executions[0].id,  # Reference to first execution
                analysis_date=end_date,
                symbol=symbol,
                account_id=account_id or "ALL",
                
                # Slippage statistics
                avg_slippage_pips=Decimal(str(statistics.mean(slippage_pips))),
                median_slippage_pips=Decimal(str(statistics.median(slippage_pips))),
                max_slippage_pips=Decimal(str(max(slippage_pips))),
                min_slippage_pips=Decimal(str(min(slippage_pips))),
                std_slippage_pips=Decimal(str(statistics.stdev(slippage_pips) if len(slippage_pips) > 1 else 0)),
                
                # Slippage distribution
                positive_slippage_count=sum(1 for s in slippage_pips if s > 0),
                negative_slippage_count=sum(1 for s in slippage_pips if s < 0),
                zero_slippage_count=sum(1 for s in slippage_pips if s == 0),
                
                # Quality distribution
                excellent_executions=sum(1 for exec in executions if exec.execution_quality == ExecutionQuality.EXCELLENT),
                good_executions=sum(1 for exec in executions if exec.execution_quality == ExecutionQuality.GOOD),
                fair_executions=sum(1 for exec in executions if exec.execution_quality == ExecutionQuality.FAIR),
                poor_executions=sum(1 for exec in executions if exec.execution_quality == ExecutionQuality.POOR),
                very_poor_executions=sum(1 for exec in executions if exec.execution_quality == ExecutionQuality.VERY_POOR),
                
                # Sample size
                total_executions=len(executions),
                total_volume=sum(float(exec.volume) for exec in executions)
            )
            
            # Calculate market impact and costs
            market_impact_metrics = await self._calculate_market_impact_analysis(executions)
            analysis.market_impact_bps = market_impact_metrics.get('market_impact_bps')
            analysis.timing_cost_bps = market_impact_metrics.get('timing_cost_bps')
            analysis.opportunity_cost_bps = market_impact_metrics.get('opportunity_cost_bps')
            
            session.add(analysis)
            await session.flush()
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing slippage: {str(e)}")
            raise
    
    async def get_venue_performance(
        self,
        session: AsyncSession,
        venue: Optional[ExecutionVenue] = None,
        symbol: Optional[str] = None,
        period_days: int = 30
    ) -> List[VenuePerformance]:
        """
        Get venue performance metrics.
        
        Args:
            session: Database session
            venue: Optional venue filter
            symbol: Optional symbol filter
            period_days: Analysis period in days
            
        Returns:
            List of VenuePerformance records
        """
        try:
            query = select(VenuePerformance).where(
                VenuePerformance.performance_date >= datetime.utcnow() - timedelta(days=period_days)
            )
            
            if venue:
                query = query.where(VenuePerformance.execution_venue == venue)
            if symbol:
                query = query.where(VenuePerformance.symbol == symbol)
            
            query = query.order_by(desc(VenuePerformance.performance_score))
            
            result = await session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting venue performance: {str(e)}")
            raise
    
    async def get_execution_alerts(
        self,
        session: AsyncSession,
        symbol: Optional[str] = None,
        severity: Optional[str] = None,
        unresolved_only: bool = True
    ) -> List[ExecutionAlert]:
        """
        Get execution quality alerts.
        
        Args:
            session: Database session
            symbol: Optional symbol filter
            severity: Optional severity filter
            unresolved_only: Only return unresolved alerts
            
        Returns:
            List of ExecutionAlert records
        """
        try:
            query = select(ExecutionAlert)
            
            conditions = []
            if symbol:
                conditions.append(ExecutionAlert.symbol == symbol)
            if severity:
                conditions.append(ExecutionAlert.severity == severity)
            if unresolved_only:
                conditions.append(ExecutionAlert.is_resolved == False)
            
            if conditions:
                query = query.where(and_(*conditions))
            
            query = query.order_by(desc(ExecutionAlert.created_at))
            
            result = await session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting execution alerts: {str(e)}")
            raise
    
    async def create_execution_benchmark(
        self,
        session: AsyncSession,
        benchmark_data: Dict[str, Any]
    ) -> ExecutionBenchmark:
        """Create execution benchmark for symbol/venue/conditions."""
        try:
            benchmark = ExecutionBenchmark(**benchmark_data)
            session.add(benchmark)
            await session.flush()
            return benchmark
            
        except Exception as e:
            logger.error(f"Error creating execution benchmark: {str(e)}")
            raise
    
    async def get_execution_cost_analysis(
        self,
        session: AsyncSession,
        execution_id: str
    ) -> Optional[ExecutionCostAnalysis]:
        """Get detailed execution cost analysis for a specific execution."""
        try:
            query = select(ExecutionCostAnalysis).where(
                ExecutionCostAnalysis.execution_id == execution_id
            )
            
            result = await session.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting execution cost analysis: {str(e)}")
            raise
    
    async def calculate_implementation_shortfall(
        self,
        session: AsyncSession,
        execution_id: str,
        arrival_price: float,
        decision_price: float
    ) -> ExecutionCostAnalysis:
        """
        Calculate implementation shortfall analysis for an execution.
        
        Args:
            session: Database session
            execution_id: Execution ID
            arrival_price: Price when decision was made
            decision_price: Price when order was submitted
            
        Returns:
            ExecutionCostAnalysis record
        """
        try:
            # Get execution record
            exec_query = select(TradeExecution).where(TradeExecution.id == execution_id)
            result = await session.execute(exec_query)
            execution = result.scalar_one_or_none()
            
            if not execution:
                raise ValueError(f"Execution not found: {execution_id}")
            
            execution_price = float(execution.executed_price)
            
            # Calculate shortfall components
            decision_shortfall = self._calculate_price_difference_bps(
                decision_price, arrival_price, execution.symbol
            )
            execution_shortfall = self._calculate_price_difference_bps(
                execution_price, decision_price, execution.symbol
            )
            total_shortfall = self._calculate_price_difference_bps(
                execution_price, arrival_price, execution.symbol
            )
            
            # Calculate cost components
            commission_cost = self._calculate_commission_bps(
                float(execution.commission), float(execution.volume), execution_price
            )
            spread_cost = self._calculate_spread_bps(
                float(execution.spread) if execution.spread else 0, execution_price
            )
            
            # Market impact estimation (simplified)
            market_impact_cost = abs(execution_shortfall) * 0.6  # Assume 60% of execution shortfall is market impact
            timing_cost = abs(decision_shortfall) * 0.8  # Assume 80% of decision shortfall is timing cost
            
            # Create cost analysis
            cost_analysis = ExecutionCostAnalysis(
                execution_id=execution_id,
                analysis_timestamp=datetime.utcnow(),
                symbol=execution.symbol,
                account_id=execution.account_id,
                
                # Cost components
                market_impact_cost=Decimal(str(market_impact_cost)),
                timing_cost=Decimal(str(timing_cost)),
                opportunity_cost=Decimal(str(abs(total_shortfall) * 0.1)),  # 10% opportunity cost
                commission_cost=Decimal(str(commission_cost)),
                spread_cost=Decimal(str(spread_cost)),
                
                # Total costs
                total_explicit_cost=Decimal(str(commission_cost + spread_cost)),
                total_implicit_cost=Decimal(str(market_impact_cost + timing_cost)),
                total_execution_cost=Decimal(str(commission_cost + spread_cost + market_impact_cost + timing_cost)),
                
                # Implementation shortfall
                arrival_price=Decimal(str(arrival_price)),
                decision_price=Decimal(str(decision_price)),
                execution_price=Decimal(str(execution_price)),
                
                decision_shortfall=Decimal(str(decision_shortfall)),
                execution_shortfall=Decimal(str(execution_shortfall)),
                total_shortfall=Decimal(str(total_shortfall)),
                
                # Quality assessment
                cost_efficiency_score=Decimal(str(max(0, 100 - abs(total_shortfall) * 10)))  # Simple scoring
            )
            
            session.add(cost_analysis)
            await session.flush()
            
            return cost_analysis
            
        except Exception as e:
            logger.error(f"Error calculating implementation shortfall: {str(e)}")
            raise
    
    # Private helper methods
    
    async def _calculate_slippage_metrics(self, execution_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate slippage metrics for an execution."""
        symbol = execution_data['symbol']
        executed_price = float(execution_data['executed_price'])
        market_price_at_request = float(execution_data['market_price_at_request'])
        requested_price = execution_data.get('requested_price')
        
        # Calculate market slippage (always calculated)
        market_slippage = executed_price - market_price_at_request
        
        # Calculate price slippage (only for limit orders)
        price_slippage = 0
        if requested_price:
            price_slippage = executed_price - float(requested_price)
        
        # Convert to pips
        pip_value = self._pip_values.get(symbol, self._pip_values['DEFAULT'])
        slippage_pips = market_slippage / pip_value
        
        # Convert to basis points
        slippage_bps = (market_slippage / market_price_at_request) * 10000
        
        return {
            'price_slippage': Decimal(str(price_slippage)),
            'market_slippage': Decimal(str(market_slippage)),
            'slippage_pips': Decimal(str(slippage_pips)),
            'slippage_bps': Decimal(str(slippage_bps))
        }
    
    async def _determine_execution_quality(self, slippage_pips: Decimal) -> ExecutionQuality:
        """Determine execution quality based on slippage."""
        abs_slippage = abs(float(slippage_pips))
        
        if abs_slippage < 0.1:
            return ExecutionQuality.EXCELLENT
        elif abs_slippage < 0.5:
            return ExecutionQuality.GOOD
        elif abs_slippage < 1.0:
            return ExecutionQuality.FAIR
        elif abs_slippage < 2.0:
            return ExecutionQuality.POOR
        else:
            return ExecutionQuality.VERY_POOR
    
    async def _calculate_execution_costs(self, execution_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate total execution costs."""
        commission = float(execution_data.get('commission', 0))
        swap = float(execution_data.get('swap', 0))
        spread_cost = 0
        
        # Calculate spread cost if spread is available
        if execution_data.get('spread'):
            spread = float(execution_data['spread'])
            volume = float(execution_data['volume'])
            spread_cost = spread * volume / 2  # Half spread cost
        
        total_cost = commission + swap + spread_cost
        
        return {
            'total_cost': Decimal(str(total_cost)),
            'spread_cost': Decimal(str(spread_cost))
        }
    
    async def _check_execution_alerts(self, session: AsyncSession, execution: TradeExecution):
        """Check if execution triggers any alerts."""
        try:
            alerts_to_create = []
            
            # High slippage alert
            if abs(float(execution.slippage_pips)) > 2.0:
                alerts_to_create.append({
                    'execution_id': execution.id,
                    'alert_type': 'high_slippage',
                    'severity': 'high' if abs(float(execution.slippage_pips)) > 5.0 else 'medium',
                    'threshold_value': Decimal('2.0'),
                    'actual_value': abs(execution.slippage_pips),
                    'deviation_percentage': Decimal(str((abs(float(execution.slippage_pips)) - 2.0) / 2.0 * 100)),
                    'symbol': execution.symbol,
                    'account_id': execution.account_id,
                    'execution_venue': execution.execution_venue
                })
            
            # High latency alert
            if execution.execution_latency_ms > 1000:  # > 1 second
                alerts_to_create.append({
                    'execution_id': execution.id,
                    'alert_type': 'high_latency',
                    'severity': 'high' if execution.execution_latency_ms > 5000 else 'medium',
                    'threshold_value': Decimal('1000'),
                    'actual_value': Decimal(str(execution.execution_latency_ms)),
                    'deviation_percentage': Decimal(str((execution.execution_latency_ms - 1000) / 1000 * 100)),
                    'symbol': execution.symbol,
                    'account_id': execution.account_id,
                    'execution_venue': execution.execution_venue
                })
            
            # Poor fill ratio alert
            if float(execution.fill_ratio) < 0.95:
                alerts_to_create.append({
                    'execution_id': execution.id,
                    'alert_type': 'poor_fill',
                    'severity': 'medium' if float(execution.fill_ratio) > 0.8 else 'high',
                    'threshold_value': Decimal('0.95'),
                    'actual_value': execution.fill_ratio,
                    'deviation_percentage': Decimal(str((0.95 - float(execution.fill_ratio)) / 0.95 * 100)),
                    'symbol': execution.symbol,
                    'account_id': execution.account_id,
                    'execution_venue': execution.execution_venue
                })
            
            # Create alerts
            for alert_data in alerts_to_create:
                alert = ExecutionAlert(**alert_data)
                session.add(alert)
            
            if alerts_to_create:
                await session.flush()
                logger.warning(f"Created {len(alerts_to_create)} execution alerts for trade {execution.trade_id}")
            
        except Exception as e:
            logger.error(f"Error checking execution alerts: {str(e)}")
    
    async def _update_venue_performance(self, session: AsyncSession, execution: TradeExecution):
        """Update venue performance metrics (simplified version)."""
        try:
            # This would typically be done in a background task
            # For now, we'll just log that it should be updated
            logger.info(f"Venue performance update needed for {execution.execution_venue} - {execution.symbol}")
            
        except Exception as e:
            logger.error(f"Error updating venue performance: {str(e)}")
    
    async def _calculate_market_impact_analysis(self, executions: List[TradeExecution]) -> Dict[str, Any]:
        """Calculate market impact analysis for a set of executions."""
        try:
            if not executions:
                return {}
            
            # Simplified market impact calculation
            total_slippage_bps = sum(float(exec.slippage_bps) for exec in executions)
            avg_slippage_bps = total_slippage_bps / len(executions)
            
            # Estimate market impact as percentage of total slippage
            market_impact_bps = abs(avg_slippage_bps) * 0.6  # 60% attribution to market impact
            timing_cost_bps = abs(avg_slippage_bps) * 0.3    # 30% attribution to timing
            opportunity_cost_bps = abs(avg_slippage_bps) * 0.1  # 10% attribution to opportunity cost
            
            return {
                'market_impact_bps': Decimal(str(market_impact_bps)),
                'timing_cost_bps': Decimal(str(timing_cost_bps)),
                'opportunity_cost_bps': Decimal(str(opportunity_cost_bps))
            }
            
        except Exception as e:
            logger.error(f"Error calculating market impact analysis: {str(e)}")
            return {}
    
    def _calculate_price_difference_bps(self, price1: float, price2: float, symbol: str) -> float:
        """Calculate price difference in basis points."""
        if price2 == 0:
            return 0
        return ((price1 - price2) / price2) * 10000
    
    def _calculate_commission_bps(self, commission: float, volume: float, price: float) -> float:
        """Calculate commission cost in basis points."""
        if volume == 0 or price == 0:
            return 0
        notional_value = volume * price
        return (commission / notional_value) * 10000
    
    def _calculate_spread_bps(self, spread: float, price: float) -> float:
        """Calculate spread cost in basis points."""
        if price == 0:
            return 0
        return (spread / 2 / price) * 10000  # Half spread
