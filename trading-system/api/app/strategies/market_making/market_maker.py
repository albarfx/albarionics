"""
Market Making Strategy

This module implements a sophisticated market making strategy that provides
liquidity by placing bid and ask orders, using ML predictions for optimal
spread calculation and inventory management.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np

from app.strategies.base.ml_enhanced_strategy import MLEnhancedStrategy
from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate

logger = logging.getLogger(__name__)


class MarketMakingStrategy(MLEnhancedStrategy):
    """
    Market Making Strategy Implementation
    
    This strategy provides liquidity by continuously quoting bid and ask prices,
    using ML predictions to optimize spreads and manage inventory risk.
    
    Features:
    - Dynamic spread calculation based on volatility and ML predictions
    - Inventory risk management with position limits
    - Adverse selection protection using ML regime detection
    - Optimal quote placement using order flow prediction
    """
    
    def __init__(self, strategy_config, db_session):
        super().__init__(strategy_config, db_session)
        
        # Market making specific parameters
        self.base_spread_bps = self.parameters.get('base_spread_bps', 2.0)  # Base spread in basis points
        self.max_spread_bps = self.parameters.get('max_spread_bps', 10.0)  # Maximum spread
        self.min_spread_bps = self.parameters.get('min_spread_bps', 0.5)   # Minimum spread
        self.inventory_limit = self.parameters.get('inventory_limit', 10.0)  # Max inventory in lots
        self.skew_factor = self.parameters.get('skew_factor', 0.5)  # Inventory skew adjustment
        self.quote_size = self.parameters.get('quote_size', 1.0)    # Standard quote size
        self.max_quote_age = self.parameters.get('max_quote_age', 30)  # Max quote age in seconds
        
        # Market making state
        self.current_inventory = {}
        self.last_quotes = {}
        self.quote_timestamps = {}
        self.adverse_selection_score = {}
        
    async def initialize(self) -> bool:
        """Initialize market making strategy"""
        try:
            if not await super().initialize():
                return False
            
            # Initialize market making state
            for symbol in self.symbols:
                self.current_inventory[symbol] = 0.0
                self.last_quotes[symbol] = {'bid': 0.0, 'ask': 0.0}
                self.quote_timestamps[symbol] = datetime.min
                self.adverse_selection_score[symbol] = 0.0
            
            self.logger.info(f"Market Making Strategy initialized for {len(self.symbols)} symbols")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing market making strategy: {str(e)}")
            return False
    
    async def _get_technical_signal(self, indicators: Dict[str, float]) -> Optional[Tuple[SignalType, float]]:
        """Get technical signal for market making (always neutral for pure MM)"""
        # Market making doesn't rely on directional signals
        # Instead, we focus on spread optimization and inventory management
        return None
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate market making signals (bid/ask quotes)"""
        signals = []
        
        try:
            for symbol in self.symbols:
                for timeframe in self.timeframes:
                    key = f"{symbol}_{timeframe}"
                    
                    if key not in market_data or key not in self.state.indicators:
                        continue
                    
                    data = market_data[key]
                    indicators = self.state.indicators[key]
                    
                    if not isinstance(data, pd.DataFrame) or data.empty:
                        continue
                    
                    # Generate ML predictions
                    ml_predictions = await self._generate_ml_predictions(symbol, timeframe, data)
                    
                    # Generate market making quotes
                    mm_signals = await self._generate_market_making_quotes(
                        symbol, timeframe, data, indicators, ml_predictions
                    )
                    
                    signals.extend(mm_signals)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating market making signals: {str(e)}")
            return []
    
    async def _generate_market_making_quotes(
        self,
        symbol: str,
        timeframe: str,
        data: pd.DataFrame,
        indicators: Dict[str, float],
        ml_predictions: Dict[str, float]
    ) -> List[TradingSignalCreate]:
        """Generate bid and ask quotes for market making"""
        quotes = []
        
        try:
            current_price = indicators.get('current_price', data['close'].iloc[-1])
            
            # Check if we need to update quotes
            if not self._should_update_quotes(symbol, current_price):
                return quotes
            
            # Calculate optimal spread
            optimal_spread = self._calculate_optimal_spread(symbol, indicators, ml_predictions)
            
            # Calculate inventory skew
            inventory_skew = self._calculate_inventory_skew(symbol, ml_predictions)
            
            # Calculate bid and ask prices
            bid_price, ask_price = self._calculate_quote_prices(
                current_price, optimal_spread, inventory_skew
            )
            
            # Generate bid signal
            if self._should_place_bid(symbol, bid_price, ml_predictions):
                bid_signal = await self._create_market_making_signal(
                    symbol=symbol,
                    signal_type=SignalType.BUY,
                    price=bid_price,
                    timeframe=timeframe,
                    indicators=indicators,
                    ml_predictions=ml_predictions,
                    quote_type='BID'
                )
                quotes.append(bid_signal)
            
            # Generate ask signal
            if self._should_place_ask(symbol, ask_price, ml_predictions):
                ask_signal = await self._create_market_making_signal(
                    symbol=symbol,
                    signal_type=SignalType.SELL,
                    price=ask_price,
                    timeframe=timeframe,
                    indicators=indicators,
                    ml_predictions=ml_predictions,
                    quote_type='ASK'
                )
                quotes.append(ask_signal)
            
            # Update quote tracking
            self.last_quotes[symbol] = {'bid': bid_price, 'ask': ask_price}
            self.quote_timestamps[symbol] = datetime.utcnow()
            
            return quotes
            
        except Exception as e:
            self.logger.error(f"Error generating market making quotes for {symbol}: {str(e)}")
            return []
    
    def _calculate_optimal_spread(
        self,
        symbol: str,
        indicators: Dict[str, float],
        ml_predictions: Dict[str, float]
    ) -> float:
        """Calculate optimal bid-ask spread"""
        try:
            # Base spread
            base_spread = self.base_spread_bps / 10000  # Convert bps to decimal
            
            # Volatility adjustment
            volatility = ml_predictions.get('ml_current_volatility', indicators.get('atr', 0.01))
            vol_adjustment = min(volatility * 5, 0.01)  # Cap volatility impact
            
            # Market regime adjustment
            regime_confidence = ml_predictions.get('ml_regime_confidence', 0.6)
            volatility_level = ml_predictions.get('ml_volatility_level', 0.5)
            
            # Widen spread in uncertain or volatile conditions
            regime_adjustment = 1.0
            if volatility_level > 0.7:  # High volatility
                regime_adjustment = 1.5
            elif regime_confidence < 0.5:  # Uncertain regime
                regime_adjustment = 1.3
            
            # Adverse selection adjustment
            adverse_score = self.adverse_selection_score.get(symbol, 0.0)
            adverse_adjustment = 1.0 + (adverse_score * 0.5)
            
            # Calculate final spread
            optimal_spread = base_spread + vol_adjustment
            optimal_spread *= regime_adjustment * adverse_adjustment
            
            # Apply limits
            max_spread = self.max_spread_bps / 10000
            min_spread = self.min_spread_bps / 10000
            optimal_spread = max(min_spread, min(optimal_spread, max_spread))
            
            return optimal_spread
            
        except Exception as e:
            self.logger.error(f"Error calculating optimal spread: {str(e)}")
            return self.base_spread_bps / 10000
    
    def _calculate_inventory_skew(self, symbol: str, ml_predictions: Dict[str, float]) -> float:
        """Calculate inventory-based price skew"""
        try:
            current_inventory = self.current_inventory.get(symbol, 0.0)
            
            if abs(current_inventory) < 0.1:  # No significant inventory
                return 0.0
            
            # Base skew proportional to inventory
            inventory_ratio = current_inventory / self.inventory_limit
            base_skew = inventory_ratio * self.skew_factor
            
            # ML-enhanced skew adjustment
            ml_direction = ml_predictions.get('ml_price_direction', 0)
            ml_confidence = ml_predictions.get('ml_price_confidence', 0)
            
            # If ML predicts price movement against our inventory, increase skew
            if (current_inventory > 0 and ml_direction < 0) or (current_inventory < 0 and ml_direction > 0):
                base_skew *= (1 + ml_confidence * 0.5)
            
            return base_skew
            
        except Exception as e:
            self.logger.error(f"Error calculating inventory skew: {str(e)}")
            return 0.0
    
    def _calculate_quote_prices(self, mid_price: float, spread: float, skew: float) -> Tuple[float, float]:
        """Calculate bid and ask prices with inventory skew"""
        try:
            half_spread = spread / 2
            
            # Apply inventory skew to mid price
            skewed_mid = mid_price * (1 + skew)
            
            bid_price = skewed_mid - (mid_price * half_spread)
            ask_price = skewed_mid + (mid_price * half_spread)
            
            return bid_price, ask_price
            
        except Exception as e:
            self.logger.error(f"Error calculating quote prices: {str(e)}")
            return mid_price * 0.999, mid_price * 1.001
    
    def _should_update_quotes(self, symbol: str, current_price: float) -> bool:
        """Check if quotes should be updated"""
        try:
            # Check quote age
            last_quote_time = self.quote_timestamps.get(symbol, datetime.min)
            age_seconds = (datetime.utcnow() - last_quote_time).total_seconds()
            
            if age_seconds > self.max_quote_age:
                return True
            
            # Check price movement
            last_quotes = self.last_quotes.get(symbol, {'bid': 0, 'ask': 0})
            last_mid = (last_quotes['bid'] + last_quotes['ask']) / 2
            
            if last_mid > 0:
                price_change = abs(current_price - last_mid) / last_mid
                if price_change > 0.001:  # 0.1% price change
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error checking quote update condition: {str(e)}")
            return True
    
    def _should_place_bid(self, symbol: str, bid_price: float, ml_predictions: Dict[str, float]) -> bool:
        """Check if bid should be placed"""
        try:
            # Check inventory limits
            current_inventory = self.current_inventory.get(symbol, 0.0)
            if current_inventory >= self.inventory_limit:
                return False  # Already at max long position
            
            # Check ML predictions for adverse selection
            ml_direction = ml_predictions.get('ml_price_direction', 0)
            ml_confidence = ml_predictions.get('ml_price_confidence', 0)
            
            # Reduce bid probability if ML strongly predicts downward movement
            if ml_direction < 0 and ml_confidence > 0.8:
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking bid placement: {str(e)}")
            return True
    
    def _should_place_ask(self, symbol: str, ask_price: float, ml_predictions: Dict[str, float]) -> bool:
        """Check if ask should be placed"""
        try:
            # Check inventory limits
            current_inventory = self.current_inventory.get(symbol, 0.0)
            if current_inventory <= -self.inventory_limit:
                return False  # Already at max short position
            
            # Check ML predictions for adverse selection
            ml_direction = ml_predictions.get('ml_price_direction', 0)
            ml_confidence = ml_predictions.get('ml_price_confidence', 0)
            
            # Reduce ask probability if ML strongly predicts upward movement
            if ml_direction > 0 and ml_confidence > 0.8:
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking ask placement: {str(e)}")
            return True
    
    async def _create_market_making_signal(
        self,
        symbol: str,
        signal_type: SignalType,
        price: float,
        timeframe: str,
        indicators: Dict[str, float],
        ml_predictions: Dict[str, float],
        quote_type: str
    ) -> TradingSignalCreate:
        """Create market making signal"""
        try:
            # Market making signals have high confidence as they're providing liquidity
            confidence = 0.8
            
            # Adjust confidence based on ML predictions and market conditions
            regime_confidence = ml_predictions.get('ml_regime_confidence', 0.6)
            volatility_level = ml_predictions.get('ml_volatility_level', 0.5)
            
            # Reduce confidence in uncertain conditions
            if regime_confidence < 0.5 or volatility_level > 0.8:
                confidence *= 0.7
            
            # Calculate position size based on quote size and inventory
            current_inventory = self.current_inventory.get(symbol, 0.0)
            inventory_factor = max(0.1, 1.0 - abs(current_inventory) / self.inventory_limit)
            position_size = self.quote_size * inventory_factor
            
            # Market making doesn't use traditional stop loss/take profit
            # Instead, we rely on inventory management and quote updates
            
            # Combine all indicators
            enhanced_indicators = {
                **indicators,
                **ml_predictions,
                'quote_type': quote_type,
                'inventory_level': current_inventory,
                'inventory_factor': inventory_factor,
                'quote_price': price
            }
            
            return self._create_signal(
                symbol=symbol,
                signal_type=signal_type,
                current_price=price,  # Use quote price as current price
                confidence=confidence,
                timeframe=timeframe,
                indicators=enhanced_indicators,
                target_price=None,  # Market making doesn't use target prices
                stop_loss_price=None  # Market making uses inventory limits instead
            )
            
        except Exception as e:
            self.logger.error(f"Error creating market making signal: {str(e)}")
            return None
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate market making signal"""
        try:
            # Base validation
            if not await super().validate_signal(signal):
                return False
            
            # Market making specific validation
            current_inventory = self.current_inventory.get(signal.symbol, 0.0)
            
            # Check inventory limits
            if signal.signal_type == SignalType.BUY and current_inventory >= self.inventory_limit:
                return False
            
            if signal.signal_type == SignalType.SELL and current_inventory <= -self.inventory_limit:
                return False
            
            # Check quote freshness
            last_quote_time = self.quote_timestamps.get(signal.symbol, datetime.min)
            age_seconds = (datetime.utcnow() - last_quote_time).total_seconds()
            
            if age_seconds > self.max_quote_age * 2:  # Allow some buffer
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating market making signal: {str(e)}")
            return False
    
    def update_inventory(self, symbol: str, trade_volume: float, trade_side: str) -> None:
        """Update inventory after trade execution"""
        try:
            if symbol not in self.current_inventory:
                self.current_inventory[symbol] = 0.0
            
            # Update inventory based on trade
            if trade_side.upper() == 'BUY':
                self.current_inventory[symbol] += trade_volume
            else:
                self.current_inventory[symbol] -= trade_volume
            
            self.logger.info(f"Updated inventory for {symbol}: {self.current_inventory[symbol]}")
            
        except Exception as e:
            self.logger.error(f"Error updating inventory: {str(e)}")
    
    def update_adverse_selection_score(self, symbol: str, was_adverse: bool) -> None:
        """Update adverse selection score based on trade outcomes"""
        try:
            if symbol not in self.adverse_selection_score:
                self.adverse_selection_score[symbol] = 0.0
            
            # Exponential moving average of adverse selection
            alpha = 0.1
            current_score = self.adverse_selection_score[symbol]
            new_observation = 1.0 if was_adverse else 0.0
            
            self.adverse_selection_score[symbol] = alpha * new_observation + (1 - alpha) * current_score
            
        except Exception as e:
            self.logger.error(f"Error updating adverse selection score: {str(e)}")
    
    async def get_strategy_status(self) -> Dict[str, Any]:
        """Get market making strategy status"""
        try:
            base_status = await super().get_strategy_status()
            
            # Add market making specific metrics
            mm_status = {
                'current_inventory': self.current_inventory,
                'last_quotes': self.last_quotes,
                'adverse_selection_scores': self.adverse_selection_score,
                'total_inventory_exposure': sum(abs(inv) for inv in self.current_inventory.values()),
                'inventory_utilization': {
                    symbol: abs(inv) / self.inventory_limit 
                    for symbol, inv in self.current_inventory.items()
                }
            }
            
            base_status.update(mm_status)
            return base_status
            
        except Exception as e:
            self.logger.error(f"Error getting market making status: {str(e)}")
            return await super().get_strategy_status()
