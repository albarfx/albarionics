"""
Dynamic Position Sizing Service for Real-World Trading Operations.
Provides intelligent position sizing based on market conditions, volatility, and risk metrics.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
import math
import statistics
import logging
from decimal import Decimal
import json
import fnmatch

from app.models.dynamic_position_sizing import (
    MarketCondition, PositionSizingRule, DynamicPositionSize, VolatilityModel,
    LiquidityModel, PositionSizingAlert, PositionSizingPerformance,
    VolatilityRegime, LiquidityRegime, SizingMethod
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class DynamicPositionSizingService(BaseService):
    """Service for dynamic position sizing based on market conditions."""
    
    def __init__(self):
        super().__init__()
        self._volatility_cache = {}
        self._liquidity_cache = {}
        self._cache_duration = 300  # 5 minutes
    
    async def calculate_position_size(
        self,
        session: AsyncSession,
        account_id: str,
        symbol: str,
        side: str,
        account_equity: float,
        risk_amount: float,
        entry_price: Optional[float] = None,
        stop_distance_pips: Optional[float] = None,
        custom_parameters: Optional[Dict[str, Any]] = None
    ) -> DynamicPositionSize:
        """
        Calculate dynamic position size based on current market conditions.
        
        Args:
            session: Database session
            account_id: Trading account ID
            symbol: Trading symbol
            side: Trade side (buy/sell)
            account_equity: Current account equity
            risk_amount: Maximum risk amount in dollars
            entry_price: Optional entry price
            stop_distance_pips: Optional stop loss distance in pips
            custom_parameters: Optional custom parameters
            
        Returns:
            DynamicPositionSize record with calculated size
        """
        try:
            # Get current market conditions
            market_condition = await self._get_current_market_condition(session, symbol)
            
            # Get applicable sizing rule
            sizing_rule = await self._get_applicable_sizing_rule(
                session, symbol, account_id, market_condition
            )
            
            if not sizing_rule:
                # Create default rule if none exists
                sizing_rule = await self._create_default_sizing_rule(session, symbol)
            
            # Calculate base position size
            base_size = await self._calculate_base_position_size(
                sizing_rule, account_equity, risk_amount, stop_distance_pips, entry_price
            )
            
            # Apply market condition adjustments
            adjustments = await self._calculate_market_adjustments(
                session, market_condition, sizing_rule, symbol, account_id
            )
            
            # Calculate final position size
            adjusted_size = base_size * adjustments['total_adjustment']
            final_size = await self._apply_position_limits(
                adjusted_size, sizing_rule, account_equity, entry_price
            )
            
            # Create position size record
            position_size = DynamicPositionSize(
                account_id=account_id,
                symbol=symbol,
                side=side,
                market_condition_id=market_condition.id,
                sizing_rule_id=sizing_rule.id,
                account_equity=Decimal(str(account_equity)),
                risk_amount=Decimal(str(risk_amount)),
                stop_distance_pips=Decimal(str(stop_distance_pips)) if stop_distance_pips else None,
                entry_price=Decimal(str(entry_price)) if entry_price else None,
                sizing_method=sizing_rule.primary_method,
                base_position_size=Decimal(str(base_size)),
                volatility_adjustment=Decimal(str(adjustments['volatility_adjustment'])),
                liquidity_adjustment=Decimal(str(adjustments['liquidity_adjustment'])),
                correlation_adjustment=Decimal(str(adjustments['correlation_adjustment'])),
                session_adjustment=Decimal(str(adjustments['session_adjustment'])),
                risk_adjustment=Decimal(str(adjustments['risk_adjustment'])),
                adjusted_position_size=Decimal(str(adjusted_size)),
                final_position_size=Decimal(str(final_size)),
                position_risk_percent=Decimal(str((risk_amount / account_equity) * 100)),
                position_value_percent=Decimal(str((final_size * (entry_price or 1.0) / account_equity) * 100)),
                expected_volatility=market_condition.current_volatility,
                confidence_score=Decimal(str(adjustments['confidence_score'])),
                data_freshness_score=Decimal(str(adjustments['data_freshness_score'])),
                calculation_method_details=adjustments['method_details'],
                adjustment_breakdown=adjustments['breakdown'],
                calculated_at=datetime.utcnow(),
                valid_until=datetime.utcnow() + timedelta(minutes=15)  # 15-minute validity
            )
            
            session.add(position_size)
            await session.flush()
            
            # Check for alerts
            await self._check_position_sizing_alerts(session, position_size, market_condition)
            
            return position_size
            
        except Exception as e:
            logger.error(f"Error calculating position size: {str(e)}")
            raise
    
    async def assess_market_conditions(
        self,
        session: AsyncSession,
        symbol: str,
        current_price: float,
        bid_price: float,
        ask_price: float,
        volume: float,
        trading_session: str
    ) -> MarketCondition:
        """
        Assess current market conditions for position sizing.
        
        Args:
            session: Database session
            symbol: Trading symbol
            current_price: Current market price
            bid_price: Current bid price
            ask_price: Current ask price
            volume: Current volume
            trading_session: Current trading session
            
        Returns:
            MarketCondition record
        """
        try:
            # Calculate volatility metrics
            volatility_metrics = await self._calculate_volatility_metrics(
                session, symbol, current_price
            )
            
            # Calculate liquidity metrics
            liquidity_metrics = await self._calculate_liquidity_metrics(
                session, symbol, bid_price, ask_price, volume
            )
            
            # Assess market microstructure
            microstructure_metrics = await self._assess_market_microstructure(
                session, symbol, current_price, volume
            )
            
            # Calculate risk metrics
            risk_metrics = await self._calculate_risk_metrics(
                session, symbol, current_price
            )
            
            # Determine regimes
            volatility_regime = await self._classify_volatility_regime(
                volatility_metrics['current_volatility'],
                volatility_metrics['volatility_percentile']
            )
            
            liquidity_regime = await self._classify_liquidity_regime(
                liquidity_metrics['spread_normalized'],
                liquidity_metrics['volume_percentile']
            )
            
            # Create market condition record
            market_condition = MarketCondition(
                symbol=symbol,
                assessment_time=datetime.utcnow(),
                
                # Volatility metrics
                current_volatility=Decimal(str(volatility_metrics['current_volatility'])),
                atr_14=Decimal(str(volatility_metrics['atr_14'])),
                atr_normalized=Decimal(str(volatility_metrics['atr_normalized'])),
                volatility_percentile=Decimal(str(volatility_metrics['volatility_percentile'])),
                volatility_regime=volatility_regime,
                
                # Liquidity metrics
                bid_ask_spread=Decimal(str(ask_price - bid_price)),
                spread_normalized=Decimal(str(liquidity_metrics['spread_normalized'])),
                average_volume=Decimal(str(liquidity_metrics['average_volume'])),
                volume_percentile=Decimal(str(liquidity_metrics['volume_percentile'])),
                liquidity_regime=liquidity_regime,
                
                # Market microstructure
                order_book_depth=Decimal(str(microstructure_metrics.get('order_book_depth', 0))),
                market_impact_estimate=Decimal(str(microstructure_metrics.get('market_impact_estimate', 0))),
                
                # Trend and momentum
                trend_strength=Decimal(str(microstructure_metrics.get('trend_strength', 0))),
                momentum_score=Decimal(str(microstructure_metrics.get('momentum_score', 0))),
                
                # Risk metrics
                correlation_risk=Decimal(str(risk_metrics.get('correlation_risk', 0))),
                concentration_risk=Decimal(str(risk_metrics.get('concentration_risk', 0))),
                
                # Session information
                trading_session=trading_session,
                session_liquidity_factor=Decimal(str(self._get_session_liquidity_factor(trading_session))),
                
                data_quality_score=Decimal(str(self._calculate_data_quality_score(
                    volatility_metrics, liquidity_metrics, microstructure_metrics
                )))
            )
            
            session.add(market_condition)
            await session.flush()
            
            return market_condition
            
        except Exception as e:
            logger.error(f"Error assessing market conditions: {str(e)}")
            raise
    
    async def create_sizing_rule(
        self,
        session: AsyncSession,
        rule_data: Dict[str, Any]
    ) -> PositionSizingRule:
        """Create a new position sizing rule."""
        try:
            rule = PositionSizingRule(**rule_data)
            session.add(rule)
            await session.flush()
            return rule
            
        except Exception as e:
            logger.error(f"Error creating sizing rule: {str(e)}")
            raise
    
    async def get_position_sizing_alerts(
        self,
        session: AsyncSession,
        account_id: Optional[str] = None,
        symbol: Optional[str] = None,
        severity: Optional[str] = None,
        unresolved_only: bool = True
    ) -> List[PositionSizingAlert]:
        """Get position sizing alerts."""
        try:
            query = select(PositionSizingAlert)
            
            conditions = []
            if account_id:
                conditions.append(PositionSizingAlert.account_id == account_id)
            if symbol:
                conditions.append(PositionSizingAlert.symbol == symbol)
            if severity:
                conditions.append(PositionSizingAlert.severity == severity)
            if unresolved_only:
                conditions.append(PositionSizingAlert.is_resolved == False)
            
            if conditions:
                query = query.where(and_(*conditions))
            
            query = query.order_by(desc(PositionSizingAlert.created_at))
            
            result = await session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting position sizing alerts: {str(e)}")
            raise
    
    async def update_volatility_model(
        self,
        session: AsyncSession,
        symbol: str,
        model_type: str,
        volatility_data: Dict[str, Any]
    ) -> VolatilityModel:
        """Update volatility model for a symbol."""
        try:
            # Find existing model or create new one
            query = select(VolatilityModel).where(
                and_(
                    VolatilityModel.symbol == symbol,
                    VolatilityModel.model_type == model_type,
                    VolatilityModel.is_active == True
                )
            )
            
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            
            if model:
                # Update existing model
                for key, value in volatility_data.items():
                    if hasattr(model, key):
                        setattr(model, key, value)
                model.last_updated = datetime.utcnow()
            else:
                # Create new model
                model_data = {
                    'symbol': symbol,
                    'model_type': model_type,
                    'last_updated': datetime.utcnow(),
                    **volatility_data
                }
                model = VolatilityModel(**model_data)
                session.add(model)
            
            await session.flush()
            return model
            
        except Exception as e:
            logger.error(f"Error updating volatility model: {str(e)}")
            raise
    
    async def update_liquidity_model(
        self,
        session: AsyncSession,
        symbol: str,
        liquidity_data: Dict[str, Any]
    ) -> LiquidityModel:
        """Update liquidity model for a symbol."""
        try:
            # Find existing model or create new one
            query = select(LiquidityModel).where(
                and_(
                    LiquidityModel.symbol == symbol,
                    LiquidityModel.is_active == True
                )
            )
            
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            
            if model:
                # Update existing model
                for key, value in liquidity_data.items():
                    if hasattr(model, key):
                        setattr(model, key, value)
            else:
                # Create new model
                model_data = {
                    'symbol': symbol,
                    **liquidity_data
                }
                model = LiquidityModel(**model_data)
                session.add(model)
            
            await session.flush()
            return model
            
        except Exception as e:
            logger.error(f"Error updating liquidity model: {str(e)}")
            raise
    
    # Private helper methods
    
    async def _get_current_market_condition(
        self,
        session: AsyncSession,
        symbol: str
    ) -> MarketCondition:
        """Get the most recent market condition for a symbol."""
        query = select(MarketCondition).where(
            MarketCondition.symbol == symbol
        ).order_by(desc(MarketCondition.assessment_time)).limit(1)
        
        result = await session.execute(query)
        condition = result.scalar_one_or_none()
        
        if not condition or (datetime.utcnow() - condition.assessment_time).seconds > 300:
            # Create default condition if none exists or too old
            condition = await self._create_default_market_condition(session, symbol)
        
        return condition
    
    async def _get_applicable_sizing_rule(
        self,
        session: AsyncSession,
        symbol: str,
        account_id: str,
        market_condition: MarketCondition
    ) -> Optional[PositionSizingRule]:
        """Get the most applicable sizing rule for the given conditions."""
        query = select(PositionSizingRule).where(
            PositionSizingRule.is_active == True
        ).order_by(desc(PositionSizingRule.priority))
        
        result = await session.execute(query)
        all_rules = result.scalars().all()
        
        # Filter rules by applicability
        applicable_rules = []
        for rule in all_rules:
            if await self._is_rule_applicable(rule, symbol, account_id, market_condition):
                applicable_rules.append(rule)
        
        return applicable_rules[0] if applicable_rules else None
    
    async def _is_rule_applicable(
        self,
        rule: PositionSizingRule,
        symbol: str,
        account_id: str,
        market_condition: MarketCondition
    ) -> bool:
        """Check if a sizing rule is applicable to the given conditions."""
        # Check symbol pattern
        if rule.symbol_pattern and not fnmatch.fnmatch(symbol, rule.symbol_pattern):
            return False
        
        # Check account pattern
        if rule.account_pattern and not fnmatch.fnmatch(account_id, rule.account_pattern):
            return False
        
        # Check volatility regime filter
        if rule.volatility_regime_filter:
            try:
                allowed_regimes = json.loads(rule.volatility_regime_filter)
                if market_condition.volatility_regime.value not in allowed_regimes:
                    return False
            except (json.JSONDecodeError, AttributeError):
                pass
        
        # Check liquidity regime filter
        if rule.liquidity_regime_filter:
            try:
                allowed_regimes = json.loads(rule.liquidity_regime_filter)
                if market_condition.liquidity_regime.value not in allowed_regimes:
                    return False
            except (json.JSONDecodeError, AttributeError):
                pass
        
        # Check session filter
        if rule.session_filter:
            try:
                allowed_sessions = json.loads(rule.session_filter)
                if market_condition.trading_session not in allowed_sessions:
                    return False
            except (json.JSONDecodeError, AttributeError):
                pass
        
        return True
    
    async def _calculate_base_position_size(
        self,
        rule: PositionSizingRule,
        account_equity: float,
        risk_amount: float,
        stop_distance_pips: Optional[float],
        entry_price: Optional[float]
    ) -> float:
        """Calculate base position size using the specified method."""
        method = rule.primary_method
        
        if method == SizingMethod.FIXED_PERCENT:
            return self._calculate_fixed_percent_size(rule, account_equity)
        
        elif method == SizingMethod.VOLATILITY_ADJUSTED:
            return await self._calculate_volatility_adjusted_size(
                rule, account_equity, risk_amount
            )
        
        elif method == SizingMethod.ATR_BASED:
            return await self._calculate_atr_based_size(
                rule, account_equity, risk_amount, stop_distance_pips
            )
        
        elif method == SizingMethod.KELLY_CRITERION:
            return await self._calculate_kelly_size(
                rule, account_equity, risk_amount
            )
        
        elif method == SizingMethod.VAR_BASED:
            return await self._calculate_var_based_size(
                rule, account_equity, risk_amount
            )
        
        else:
            # Default to fixed percent
            return self._calculate_fixed_percent_size(rule, account_equity)
    
    def _calculate_fixed_percent_size(
        self,
        rule: PositionSizingRule,
        account_equity: float
    ) -> float:
        """Calculate position size as fixed percentage of equity."""
        risk_percent = float(rule.base_risk_percent) / 100
        return account_equity * risk_percent
    
    async def _calculate_volatility_adjusted_size(
        self,
        rule: PositionSizingRule,
        account_equity: float,
        risk_amount: float
    ) -> float:
        """Calculate volatility-adjusted position size."""
        base_size = self._calculate_fixed_percent_size(rule, account_equity)
        
        # Adjust for volatility (inverse relationship)
        volatility_adjustment = 1.0 / (1.0 + float(rule.volatility_multiplier))
        
        return base_size * volatility_adjustment
    
    async def _calculate_atr_based_size(
        self,
        rule: PositionSizingRule,
        account_equity: float,
        risk_amount: float,
        stop_distance_pips: Optional[float]
    ) -> float:
        """Calculate ATR-based position size."""
        if not stop_distance_pips:
            return self._calculate_fixed_percent_size(rule, account_equity)
        
        # Position size = Risk Amount / (Stop Distance * Pip Value)
        # Simplified calculation - would need actual pip values
        pip_value = 10.0  # Simplified - should be calculated based on symbol
        position_size = risk_amount / (stop_distance_pips * pip_value)
        
        return min(position_size, account_equity * 0.1)  # Cap at 10% of equity
    
    async def _calculate_kelly_size(
        self,
        rule: PositionSizingRule,
        account_equity: float,
        risk_amount: float
    ) -> float:
        """Calculate Kelly Criterion position size."""
        # Simplified Kelly calculation
        # Kelly % = (bp - q) / b
        # where b = odds, p = win probability, q = loss probability
        
        # Default assumptions (would be calculated from historical data)
        win_probability = 0.55  # 55% win rate
        avg_win = 1.5  # Average win is 1.5x risk
        avg_loss = 1.0  # Average loss is 1x risk
        
        kelly_percent = (win_probability * avg_win - (1 - win_probability) * avg_loss) / avg_win
        kelly_percent = max(0, min(kelly_percent, 0.25))  # Cap at 25%
        
        return account_equity * kelly_percent
    
    async def _calculate_var_based_size(
        self,
        rule: PositionSizingRule,
        account_equity: float,
        risk_amount: float
    ) -> float:
        """Calculate VaR-based position size."""
        # Simplified VaR-based sizing
        # Position size based on portfolio VaR limits
        
        var_limit_percent = 0.02  # 2% daily VaR limit
        expected_volatility = 0.015  # 1.5% daily volatility assumption
        
        max_position_value = (account_equity * var_limit_percent) / expected_volatility
        
        return min(max_position_value, account_equity * 0.1)  # Cap at 10%
    
    async def _calculate_market_adjustments(
        self,
        session: AsyncSession,
        market_condition: MarketCondition,
        rule: PositionSizingRule,
        symbol: str,
        account_id: str
    ) -> Dict[str, Any]:
        """Calculate all market condition adjustments."""
        # Volatility adjustment
        volatility_adj = await self._calculate_volatility_adjustment(
            market_condition, rule
        )
        
        # Liquidity adjustment
        liquidity_adj = await self._calculate_liquidity_adjustment(
            market_condition, rule
        )
        
        # Correlation adjustment
        correlation_adj = await self._calculate_correlation_adjustment(
            session, market_condition, rule, symbol, account_id
        )
        
        # Session adjustment
        session_adj = await self._calculate_session_adjustment(
            market_condition, rule
        )
        
        # Risk adjustment
        risk_adj = await self._calculate_risk_adjustment(
            market_condition, rule
        )
        
        # Total adjustment
        total_adj = volatility_adj * liquidity_adj * correlation_adj * session_adj * risk_adj
        
        # Confidence and freshness scores
        confidence_score = self._calculate_confidence_score(market_condition)
        freshness_score = self._calculate_freshness_score(market_condition)
        
        return {
            'volatility_adjustment': volatility_adj,
            'liquidity_adjustment': liquidity_adj,
            'correlation_adjustment': correlation_adj,
            'session_adjustment': session_adj,
            'risk_adjustment': risk_adj,
            'total_adjustment': total_adj,
            'confidence_score': confidence_score,
            'data_freshness_score': freshness_score,
            'method_details': {
                'volatility_regime': market_condition.volatility_regime.value,
                'liquidity_regime': market_condition.liquidity_regime.value,
                'trading_session': market_condition.trading_session
            },
            'breakdown': {
                'volatility_factor': volatility_adj,
                'liquidity_factor': liquidity_adj,
                'correlation_factor': correlation_adj,
                'session_factor': session_adj,
                'risk_factor': risk_adj
            }
        }
    
    async def _calculate_volatility_adjustment(
        self,
        market_condition: MarketCondition,
        rule: PositionSizingRule
    ) -> float:
        """Calculate volatility-based adjustment factor."""
        current_vol = float(market_condition.current_volatility)
        vol_percentile = float(market_condition.volatility_percentile)
        
        # Inverse relationship: higher volatility = smaller position
        if market_condition.volatility_regime == VolatilityRegime.VERY_HIGH:
            return 0.5  # 50% of normal size
        elif market_condition.volatility_regime == VolatilityRegime.HIGH:
            return 0.7  # 70% of normal size
        elif market_condition.volatility_regime == VolatilityRegime.NORMAL:
            return 1.0  # Normal size
        elif market_condition.volatility_regime == VolatilityRegime.LOW:
            return 1.2  # 120% of normal size
        else:  # VERY_LOW
            return 1.5  # 150% of normal size
    
    async def _calculate_liquidity_adjustment(
        self,
        market_condition: MarketCondition,
        rule: PositionSizingRule
    ) -> float:
        """Calculate liquidity-based adjustment factor."""
        if market_condition.liquidity_regime == LiquidityRegime.VERY_LOW:
            return 0.3  # 30% of normal size
        elif market_condition.liquidity_regime == LiquidityRegime.LOW:
            return 0.6  # 60% of normal size
        elif market_condition.liquidity_regime == LiquidityRegime.NORMAL:
            return 1.0  # Normal size
        elif market_condition.liquidity_regime == LiquidityRegime.HIGH:
            return 1.1  # 110% of normal size
        else:  # VERY_HIGH
            return 1.2  # 120% of normal size
    
    async def _calculate_correlation_adjustment(
        self,
        session: AsyncSession,
        market_condition: MarketCondition,
        rule: PositionSizingRule,
        symbol: str,
        account_id: str
    ) -> float:
        """Calculate correlation-based adjustment factor."""
        correlation_risk = float(market_condition.correlation_risk or 0)
        
        # Higher correlation = smaller position
        if correlation_risk > 0.8:
            return 0.5  # High correlation, reduce size
        elif correlation_risk > 0.6:
            return 0.7
        elif correlation_risk > 0.4:
            return 0.9
        else:
            return 1.0  # Low correlation, normal size
    
    async def _calculate_session_adjustment(
        self,
        market_condition: MarketCondition,
        rule: PositionSizingRule
    ) -> float:
        """Calculate session-based adjustment factor."""
        session_factor = float(market_condition.session_liquidity_factor)
        
        # Apply session multipliers from rule if available
        if rule.session_multipliers:
            try:
                multipliers = json.loads(rule.session_multipliers)
                session_multiplier = multipliers.get(market_condition.trading_session, 1.0)
                return session_factor * session_multiplier
            except (json.JSONDecodeError, TypeError):
                pass
        
        return session_factor
    
    async def _calculate_risk_adjustment(
        self,
        market_condition: MarketCondition,
        rule: PositionSizingRule
    ) -> float:
        """Calculate risk-based adjustment factor."""
        concentration_risk = float(market_condition.concentration_risk or 0)
        
        # Higher concentration = smaller additional positions
        if concentration_risk > 50:  # > 50% concentration
            return 0.3
        elif concentration_risk > 30:  # > 30% concentration
            return 0.6
        elif concentration_risk > 20:  # > 20% concentration
            return 0.8
        else:
            return 1.0
    
    async def _apply_position_limits(
        self,
        position_size: float,
        rule: PositionSizingRule,
        account_equity: float,
        entry_price: Optional[float]
    ) -> float:
        """Apply position size limits."""
        # Apply minimum and maximum size limits
        min_size = float(rule.min_position_size)
        max_size = float(rule.max_position_size)
        
        # Apply percentage limits
        max_position_value = account_equity * (float(rule.max_position_percent) / 100)
        if entry_price:
            max_size_by_value = max_position_value / entry_price
            max_size = min(max_size, max_size_by_value)
        
        return max(min_size, min(position_size, max_size))
    
    async def _check_position_sizing_alerts(
        self,
        session: AsyncSession,
        position_size: DynamicPositionSize,
        market_condition: MarketCondition
    ):
        """Check for position sizing alerts."""
        alerts_to_create = []
        
        # Check for oversized position
        if float(position_size.position_value_percent) > 15.0:  # > 15% of equity
            alerts_to_create.append({
                'position_size_id': position_size.id,
                'alert_type': 'oversized_position',
                'severity': 'high' if float(position_size.position_value_percent) > 25.0 else 'medium',
                'threshold_value': Decimal('15.0'),
                'actual_value': position_size.position_value_percent,
                'risk_level': 'high',
                'symbol': position_size.symbol,
                'account_id': position_size.account_id,
                'alert_message': f'Position size is {position_size.position_value_percent}% of equity, exceeding 15% threshold',
                'recommended_action': 'Consider reducing position size or increasing account equity'
            })
        
        # Check for high risk position
        if float(position_size.position_risk_percent) > 5.0:  # > 5% risk
            alerts_to_create.append({
                'position_size_id': position_size.id,
                'alert_type': 'high_risk_position',
                'severity': 'high' if float(position_size.position_risk_percent) > 10.0 else 'medium',
                'threshold_value': Decimal('5.0'),
                'actual_value': position_size.position_risk_percent,
                'risk_level': 'elevated',
                'symbol': position_size.symbol,
                'account_id': position_size.account_id,
                'alert_message': f'Position risk is {position_size.position_risk_percent}% of equity, exceeding 5% threshold',
                'recommended_action': 'Consider tightening stop loss or reducing position size'
            })
        
        # Check for low confidence calculation
        if float(position_size.confidence_score) < 70.0:
            alerts_to_create.append({
                'position_size_id': position_size.id,
                'alert_type': 'low_confidence_calculation',
                'severity': 'medium',
                'threshold_value': Decimal('70.0'),
                'actual_value': position_size.confidence_score,
                'risk_level': 'acceptable',
                'symbol': position_size.symbol,
                'account_id': position_size.account_id,
                'alert_message': f'Position size calculation confidence is {position_size.confidence_score}%, below 70% threshold',
                'recommended_action': 'Review market data quality and consider manual verification'
            })
        
        # Create alerts
        for alert_data in alerts_to_create:
            alert = PositionSizingAlert(**alert_data)
            session.add(alert)
        
        if alerts_to_create:
            await session.flush()
            logger.warning(f"Created {len(alerts_to_create)} position sizing alerts for {position_size.symbol}")
    
    # Additional helper methods for market condition assessment
    
    async def _calculate_volatility_metrics(
        self,
        session: AsyncSession,
        symbol: str,
        current_price: float
    ) -> Dict[str, Any]:
        """Calculate volatility metrics for market condition assessment."""
        try:
            # Get volatility model if available
            query = select(VolatilityModel).where(
                and_(
                    VolatilityModel.symbol == symbol,
                    VolatilityModel.is_active == True
                )
            ).order_by(desc(VolatilityModel.last_updated)).limit(1)
            
            result = await session.execute(query)
            vol_model = result.scalar_one_or_none()
            
            if vol_model:
                return {
                    'current_volatility': float(vol_model.current_volatility),
                    'atr_14': current_price * 0.015,  # Simplified ATR calculation
                    'atr_normalized': float(vol_model.current_volatility),
                    'volatility_percentile': float(vol_model.volatility_percentile_30d or 50.0)
                }
            else:
                # Default volatility metrics
                return {
                    'current_volatility': 0.015,  # 1.5% default volatility
                    'atr_14': current_price * 0.015,
                    'atr_normalized': 0.015,
                    'volatility_percentile': 50.0
                }
                
        except Exception as e:
            logger.error(f"Error calculating volatility metrics: {str(e)}")
            return {
                'current_volatility': 0.015,
                'atr_14': current_price * 0.015,
                'atr_normalized': 0.015,
                'volatility_percentile': 50.0
            }
    
    async def _calculate_liquidity_metrics(
        self,
        session: AsyncSession,
        symbol: str,
        bid_price: float,
        ask_price: float,
        volume: float
    ) -> Dict[str, Any]:
        """Calculate liquidity metrics for market condition assessment."""
        try:
            spread = ask_price - bid_price
            mid_price = (bid_price + ask_price) / 2
            spread_normalized = spread / mid_price if mid_price > 0 else 0.001
            
            # Get liquidity model if available
            query = select(LiquidityModel).where(
                and_(
                    LiquidityModel.symbol == symbol,
                    LiquidityModel.is_active == True
                )
            ).order_by(desc(LiquidityModel.last_calibration)).limit(1)
            
            result = await session.execute(query)
            liq_model = result.scalar_one_or_none()
            
            if liq_model:
                avg_volume = float(liq_model.average_daily_volume)
                volume_percentile = min(100.0, (volume / avg_volume) * 50.0)
            else:
                avg_volume = volume * 24  # Estimate daily volume
                volume_percentile = 50.0
            
            return {
                'spread_normalized': spread_normalized,
                'average_volume': avg_volume,
                'volume_percentile': volume_percentile
            }
            
        except Exception as e:
            logger.error(f"Error calculating liquidity metrics: {str(e)}")
            return {
                'spread_normalized': 0.001,
                'average_volume': volume * 24,
                'volume_percentile': 50.0
            }
    
    async def _assess_market_microstructure(
        self,
        session: AsyncSession,
        symbol: str,
        current_price: float,
        volume: float
    ) -> Dict[str, Any]:
        """Assess market microstructure metrics."""
        try:
            # Simplified microstructure assessment
            return {
                'order_book_depth': volume * current_price * 10,  # Estimated depth
                'market_impact_estimate': 0.001,  # 0.1% estimated impact
                'trend_strength': 0.0,  # Neutral trend
                'momentum_score': 0.0   # Neutral momentum
            }
            
        except Exception as e:
            logger.error(f"Error assessing market microstructure: {str(e)}")
            return {
                'order_book_depth': 0,
                'market_impact_estimate': 0.001,
                'trend_strength': 0.0,
                'momentum_score': 0.0
            }
    
    async def _calculate_risk_metrics(
        self,
        session: AsyncSession,
        symbol: str,
        current_price: float
    ) -> Dict[str, Any]:
        """Calculate risk metrics for position sizing."""
        try:
            # Simplified risk metrics calculation
            return {
                'correlation_risk': 0.3,  # 30% correlation assumption
                'concentration_risk': 10.0  # 10% concentration assumption
            }
            
        except Exception as e:
            logger.error(f"Error calculating risk metrics: {str(e)}")
            return {
                'correlation_risk': 0.3,
                'concentration_risk': 10.0
            }
    
    async def _classify_volatility_regime(
        self,
        current_volatility: float,
        volatility_percentile: float
    ) -> VolatilityRegime:
        """Classify volatility regime based on current metrics."""
        if volatility_percentile > 90:
            return VolatilityRegime.VERY_HIGH
        elif volatility_percentile > 75:
            return VolatilityRegime.HIGH
        elif volatility_percentile > 25:
            return VolatilityRegime.NORMAL
        elif volatility_percentile > 10:
            return VolatilityRegime.LOW
        else:
            return VolatilityRegime.VERY_LOW
    
    async def _classify_liquidity_regime(
        self,
        spread_normalized: float,
        volume_percentile: float
    ) -> LiquidityRegime:
        """Classify liquidity regime based on current metrics."""
        if spread_normalized > 0.005 or volume_percentile < 10:
            return LiquidityRegime.VERY_LOW
        elif spread_normalized > 0.003 or volume_percentile < 25:
            return LiquidityRegime.LOW
        elif spread_normalized < 0.001 and volume_percentile > 75:
            return LiquidityRegime.VERY_HIGH
        elif spread_normalized < 0.002 and volume_percentile > 50:
            return LiquidityRegime.HIGH
        else:
            return LiquidityRegime.NORMAL
    
    def _get_session_liquidity_factor(self, trading_session: str) -> float:
        """Get liquidity factor for trading session."""
        session_factors = {
            'london': 1.2,      # High liquidity
            'new_york': 1.1,    # High liquidity
            'tokyo': 0.9,       # Medium liquidity
            'sydney': 0.7,      # Lower liquidity
            'overlap': 1.3      # Highest liquidity during overlaps
        }
        return session_factors.get(trading_session, 1.0)
    
    def _calculate_data_quality_score(
        self,
        volatility_metrics: Dict[str, Any],
        liquidity_metrics: Dict[str, Any],
        microstructure_metrics: Dict[str, Any]
    ) -> float:
        """Calculate data quality score for market condition assessment."""
        # Simplified data quality scoring
        base_score = 100.0
        
        # Penalize for missing or default values
        if volatility_metrics.get('volatility_percentile', 50.0) == 50.0:
            base_score -= 10.0
        
        if liquidity_metrics.get('volume_percentile', 50.0) == 50.0:
            base_score -= 10.0
        
        return max(0.0, base_score)
    
    def _calculate_confidence_score(self, market_condition: MarketCondition) -> float:
        """Calculate confidence score for position sizing calculation."""
        base_confidence = 100.0
        
        # Reduce confidence based on data age
        age_minutes = (datetime.utcnow() - market_condition.assessment_time).total_seconds() / 60
        if age_minutes > 5:
            base_confidence -= min(30.0, age_minutes * 2)  # Reduce confidence over time
        
        # Reduce confidence for extreme market conditions
        if market_condition.volatility_regime in [VolatilityRegime.VERY_HIGH, VolatilityRegime.VERY_LOW]:
            base_confidence -= 15.0
        
        if market_condition.liquidity_regime in [LiquidityRegime.VERY_LOW]:
            base_confidence -= 20.0
        
        return max(0.0, base_confidence)
    
    def _calculate_freshness_score(self, market_condition: MarketCondition) -> float:
        """Calculate data freshness score."""
        age_minutes = (datetime.utcnow() - market_condition.assessment_time).total_seconds() / 60
        
        if age_minutes < 1:
            return 100.0
        elif age_minutes < 5:
            return 90.0
        elif age_minutes < 15:
            return 70.0
        elif age_minutes < 30:
            return 50.0
        else:
            return 30.0
    
    async def _create_default_market_condition(
        self,
        session: AsyncSession,
        symbol: str
    ) -> MarketCondition:
        """Create default market condition when none exists."""
        default_condition = MarketCondition(
            symbol=symbol,
            assessment_time=datetime.utcnow(),
            current_volatility=Decimal('0.015'),
            atr_14=Decimal('0.001'),
            atr_normalized=Decimal('0.015'),
            volatility_percentile=Decimal('50.0'),
            volatility_regime=VolatilityRegime.NORMAL,
            bid_ask_spread=Decimal('0.0002'),
            spread_normalized=Decimal('0.001'),
            average_volume=Decimal('1000000'),
            volume_percentile=Decimal('50.0'),
            liquidity_regime=LiquidityRegime.NORMAL,
            trading_session='london',
            session_liquidity_factor=Decimal('1.0'),
            data_quality_score=Decimal('80.0')
        )
        
        session.add(default_condition)
        await session.flush()
        return default_condition
    
    async def _create_default_sizing_rule(
        self,
        session: AsyncSession,
        symbol: str
    ) -> PositionSizingRule:
        """Create default sizing rule when none exists."""
        default_rule = PositionSizingRule(
            rule_name=f"Default Rule for {symbol}",
            symbol_pattern=symbol,
            primary_method=SizingMethod.FIXED_PERCENT,
            base_risk_percent=Decimal('2.0'),  # 2% risk
            max_position_percent=Decimal('10.0'),  # 10% max position
            min_position_size=Decimal('0.01'),
            max_position_size=Decimal('100.0'),
            volatility_multiplier=Decimal('1.0'),
            liquidity_multiplier=Decimal('1.0'),
            priority=0,
            is_active=True,
            description=f"Default position sizing rule for {symbol}"
        )
        
        session.add(default_rule)
        await session.flush()
        return default_rule
