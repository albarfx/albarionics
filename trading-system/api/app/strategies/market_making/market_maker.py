"""
Market Making Strategy

This module implements a sophisticated market making strategy that provides
liquidity by placing bid and ask orders around the current market price.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.strategies.base.strategy_base import BaseStrategy
from app.strategies.base.signal_generator import SignalGenerator
from app.models.strategy import Strategy, SignalType
from app.schemas.strategy import TradingSignalCreate
from app.core.exceptions import StrategyException

logger = logging.getLogger(__name__)


class MarketMakingStrategy(BaseStrategy):
    """
    Market Making Strategy Implementation
    
    This strategy provides liquidity by placing buy and sell orders around
    the current market price, profiting from the bid-ask spread.
    """
    
    def __init__(self, strategy_config: Strategy, db_session: AsyncSession):
        super().__init__(strategy_config, db_session)
        
        # Market making specific parameters
        self.spread_multiplier = self.parameters.get('spread_multiplier', 1.5)
        self.max_inventory_pct = self.parameters.get('max_inventory_pct', 0.1)  # 10% of balance
        self.quote_size = self.parameters.get('quote_size', 0.01)  # Default lot size
        self.min_spread_pips = self.parameters.get('min_spread_pips', 2)
        self.max_spread_pips = self.parameters.get('max_spread_pips', 10)
        self.inventory_skew_factor = self.parameters.get('inventory_skew_factor', 0.5)
        self.volatility_adjustment = self.parameters.get('volatility_adjustment', True)
        
        # Initialize signal generator
        self.signal_generator = SignalGenerator(str(self.config.id), "market_making")
        
        # Market making state
        self.current_inventory = {}  # Track inventory per symbol
        self.active_quotes = {}      # Track active bid/ask quotes
        self.spread_history = {}     # Track spread history for analysis
        
    async def initialize(self) -> bool:
        """Initialize the market making strategy"""
        try:
            self.logger.info(f"Initializing market making strategy: {self.name}")
            
            # Initialize inventory tracking for all symbols
            for symbol in self.symbols:
                self.current_inventory[symbol] = {
                    'position': Decimal('0'),
                    'avg_price': Decimal('0'),
                    'unrealized_pnl': Decimal('0')
                }
                self.active_quotes[symbol] = {
                    'bid_price': None,
                    'ask_price': None,
                    'bid_size': None,
                    'ask_size': None,
                    'last_update': None
                }
                self.spread_history[symbol] = []
            
            # Validate parameters
            if self.spread_multiplier <= 0:
                raise StrategyException("Spread multiplier must be positive")
            
            if not (0 < self.max_inventory_pct <= 1):
                raise StrategyException("Max inventory percentage must be between 0 and 1")
            
            self.logger.info("Market making strategy initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize market making strategy: {str(e)}")
            return False
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate market making signals (bid and ask quotes)"""
        signals = []
        
        try:
            for symbol in self.symbols:
                for timeframe in self.timeframes:
                    key = f"{symbol}_{timeframe}"
                    
                    if key not in market_data:
                        continue
                    
                    data = market_data[key]
                    if not isinstance(data, pd.DataFrame) or data.empty:
                        continue
                    
                    # Get current market conditions
                    indicators = self.state.indicators.get(key, {})
                    if not indicators:
                        continue
                    
                    # Generate bid and ask signals
                    bid_signal, ask_signal = await self._generate_market_making_quotes(
                        symbol, indicators, timeframe
                    )
                    
                    if bid_signal:
                        signals.append(bid_signal)
                    
                    if ask_signal:
                        signals.append(ask_signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating market making signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update technical indicators for market making"""
        try:
            # Calculate base technical indicators
            indicators = self._calculate_technical_indicators(data)
            
            # Add market making specific indicators
            market_making_indicators = await self._calculate_market_making_indicators(
                symbol, data, indicators
            )
            indicators.update(market_making_indicators)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating indicators for {symbol}_{timeframe}: {str(e)}")
            return {}
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate market making signal"""
        try:
            # Check inventory limits
            if not await self._check_inventory_limits(signal.symbol, signal.signal_type):
                return False
            
            # Check spread requirements
            if not await self._validate_spread_requirements(signal):
                return False
            
            # Check market conditions
            if not await self._validate_market_conditions(signal):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating signal: {str(e)}")
            return False
    
    async def _generate_market_making_quotes(
        self, 
        symbol: str, 
        indicators: Dict[str, float], 
        timeframe: str
    ) -> Tuple[Optional[TradingSignalCreate], Optional[TradingSignalCreate]]:
        """Generate bid and ask quotes for market making"""
        try:
            current_price = indicators.get('current_price', 0)
            if current_price <= 0:
                return None, None
            
            # Calculate optimal spread
            optimal_spread = await self._calculate_optimal_spread(symbol, indicators)
            
            # Calculate inventory skew
            inventory_skew = await self._calculate_inventory_skew(symbol)
            
            # Calculate bid and ask prices
            half_spread = optimal_spread / 2
            bid_price = current_price - half_spread + inventory_skew
            ask_price = current_price + half_spread + inventory_skew
            
            # Calculate quote sizes
            bid_size, ask_size = await self._calculate_quote_sizes(symbol, indicators)
            
            # Generate bid signal
            bid_signal = None
            if bid_size > 0:
                bid_confidence = await self._calculate_quote_confidence(
                    symbol, SignalType.BUY, indicators
                )
                
                bid_signal = self.signal_generator.generate_buy_signal(
                    symbol=symbol,
                    current_price=float(bid_price),
                    indicators=indicators,
                    timeframe=timeframe,
                    confidence=bid_confidence,
                    stop_loss_pct=None,  # Market making doesn't use traditional stops
                    take_profit_pct=None
                )
            
            # Generate ask signal
            ask_signal = None
            if ask_size > 0:
                ask_confidence = await self._calculate_quote_confidence(
                    symbol, SignalType.SELL, indicators
                )
                
                ask_signal = self.signal_generator.generate_sell_signal(
                    symbol=symbol,
                    current_price=float(ask_price),
                    indicators=indicators,
                    timeframe=timeframe,
                    confidence=ask_confidence,
                    stop_loss_pct=None,
                    take_profit_pct=None
                )
            
            # Update active quotes tracking
            self.active_quotes[symbol].update({
                'bid_price': bid_price,
                'ask_price': ask_price,
                'bid_size': bid_size,
                'ask_size': ask_size,
                'last_update': datetime.utcnow()
            })
            
            return bid_signal, ask_signal
            
        except Exception as e:
            self.logger.error(f"Error generating market making quotes for {symbol}: {str(e)}")
            return None, None
    
    async def _calculate_optimal_spread(self, symbol: str, indicators: Dict[str, float]) -> float:
        """Calculate optimal bid-ask spread"""
        try:
            # Base spread from ATR (volatility-based)
            atr = indicators.get('atr', 0)
            current_price = indicators.get('current_price', 0)
            
            if current_price <= 0:
                return self.min_spread_pips * 0.0001  # Default spread
            
            # Calculate volatility-based spread
            volatility_spread = (atr / current_price) * self.spread_multiplier
            
            # Convert to pips and apply limits
            spread_pips = max(self.min_spread_pips, min(self.max_spread_pips, volatility_spread * 10000))
            spread = spread_pips * 0.0001
            
            # Adjust for market conditions
            if self.volatility_adjustment:
                # Increase spread during high volatility
                rsi = indicators.get('rsi', 50)
                if rsi > 70 or rsi < 30:  # High volatility conditions
                    spread *= 1.5
                
                # Adjust for MACD divergence
                macd_histogram = indicators.get('macd_histogram', 0)
                if abs(macd_histogram) > 0.001:  # Strong momentum
                    spread *= 1.2
            
            # Store spread history for analysis
            self.spread_history[symbol].append({
                'timestamp': datetime.utcnow(),
                'spread': spread,
                'volatility': atr / current_price if current_price > 0 else 0
            })
            
            # Keep only recent history (last 100 entries)
            if len(self.spread_history[symbol]) > 100:
                self.spread_history[symbol] = self.spread_history[symbol][-100:]
            
            return spread
            
        except Exception as e:
            self.logger.error(f"Error calculating optimal spread: {str(e)}")
            return self.min_spread_pips * 0.0001
    
    async def _calculate_inventory_skew(self, symbol: str) -> float:
        """Calculate inventory skew to manage position risk"""
        try:
            inventory = self.current_inventory.get(symbol, {})
            position = float(inventory.get('position', 0))
            
            if position == 0:
                return 0.0
            
            # Calculate skew based on inventory level
            # Positive position (long) -> skew quotes lower to encourage selling
            # Negative position (short) -> skew quotes higher to encourage buying
            max_inventory = float(await self._get_account_balance()) * self.max_inventory_pct
            
            if max_inventory <= 0:
                return 0.0
            
            inventory_ratio = position / max_inventory
            skew = -inventory_ratio * self.inventory_skew_factor * 0.0001  # Convert to price units
            
            return skew
            
        except Exception as e:
            self.logger.error(f"Error calculating inventory skew: {str(e)}")
            return 0.0
    
    async def _calculate_quote_sizes(self, symbol: str, indicators: Dict[str, float]) -> Tuple[float, float]:
        """Calculate bid and ask quote sizes"""
        try:
            base_size = self.quote_size
            
            # Adjust size based on volatility
            atr = indicators.get('atr', 0)
            current_price = indicators.get('current_price', 0)
            
            if current_price > 0 and atr > 0:
                volatility_pct = (atr / current_price) * 100
                
                # Reduce size during high volatility
                if volatility_pct > 2.0:
                    size_multiplier = 0.5
                elif volatility_pct > 1.0:
                    size_multiplier = 0.75
                else:
                    size_multiplier = 1.0
                
                base_size *= size_multiplier
            
            # Adjust based on inventory
            inventory = self.current_inventory.get(symbol, {})
            position = float(inventory.get('position', 0))
            
            # Reduce bid size if long, reduce ask size if short
            bid_size = base_size
            ask_size = base_size
            
            if position > 0:  # Long position
                bid_size *= 0.5  # Reduce buying
                ask_size *= 1.5  # Increase selling
            elif position < 0:  # Short position
                bid_size *= 1.5  # Increase buying
                ask_size *= 0.5  # Reduce selling
            
            return max(0.01, bid_size), max(0.01, ask_size)
            
        except Exception as e:
            self.logger.error(f"Error calculating quote sizes: {str(e)}")
            return self.quote_size, self.quote_size
    
    async def _calculate_quote_confidence(
        self, 
        symbol: str, 
        signal_type: SignalType, 
        indicators: Dict[str, float]
    ) -> float:
        """Calculate confidence for market making quotes"""
        try:
            confidence_factors = []
            
            # Base confidence for market making is moderate
            base_confidence = 0.6
            confidence_factors.append(base_confidence)
            
            # Volatility factor - prefer stable markets
            atr = indicators.get('atr', 0)
            current_price = indicators.get('current_price', 0)
            
            if current_price > 0 and atr > 0:
                volatility_pct = (atr / current_price) * 100
                if volatility_pct < 1.0:  # Low volatility
                    volatility_factor = 0.8
                elif volatility_pct < 2.0:  # Medium volatility
                    volatility_factor = 0.6
                else:  # High volatility
                    volatility_factor = 0.4
                confidence_factors.append(volatility_factor)
            
            # Spread factor - higher confidence for wider spreads
            active_quote = self.active_quotes.get(symbol, {})
            bid_price = active_quote.get('bid_price', 0)
            ask_price = active_quote.get('ask_price', 0)
            
            if bid_price and ask_price and current_price > 0:
                spread_pct = ((ask_price - bid_price) / current_price) * 100
                if spread_pct > 0.05:  # Wide spread
                    spread_factor = 0.8
                elif spread_pct > 0.02:  # Medium spread
                    spread_factor = 0.6
                else:  # Narrow spread
                    spread_factor = 0.4
                confidence_factors.append(spread_factor)
            
            # Inventory factor - adjust confidence based on position
            inventory = self.current_inventory.get(symbol, {})
            position = float(inventory.get('position', 0))
            
            if signal_type == SignalType.BUY and position < 0:  # Buying to cover short
                inventory_factor = 0.8
            elif signal_type == SignalType.SELL and position > 0:  # Selling long position
                inventory_factor = 0.8
            else:
                inventory_factor = 0.6
            confidence_factors.append(inventory_factor)
            
            # Calculate final confidence
            final_confidence = sum(confidence_factors) / len(confidence_factors)
            return min(1.0, max(0.1, final_confidence))
            
        except Exception as e:
            self.logger.error(f"Error calculating quote confidence: {str(e)}")
            return 0.5
    
    async def _calculate_market_making_indicators(
        self, 
        symbol: str, 
        data: pd.DataFrame, 
        base_indicators: Dict[str, float]
    ) -> Dict[str, float]:
        """Calculate market making specific indicators"""
        try:
            mm_indicators = {}
            
            # Calculate bid-ask spread estimate
            high_low_spread = data['high'] - data['low']
            avg_spread = high_low_spread.rolling(20).mean().iloc[-1]
            mm_indicators['estimated_spread'] = avg_spread
            
            # Calculate volume-weighted average price (VWAP)
            if 'volume' in data.columns:
                vwap = (data['close'] * data['volume']).rolling(20).sum() / data['volume'].rolling(20).sum()
                mm_indicators['vwap'] = vwap.iloc[-1]
            
            # Calculate price momentum
            price_change_5 = data['close'].pct_change(5).iloc[-1]
            mm_indicators['momentum_5'] = price_change_5
            
            # Calculate volatility regime
            returns = data['close'].pct_change()
            volatility = returns.rolling(20).std().iloc[-1]
            avg_volatility = returns.rolling(100).std().iloc[-1] if len(data) >= 100 else volatility
            
            if avg_volatility > 0:
                volatility_regime = volatility / avg_volatility
                mm_indicators['volatility_regime'] = volatility_regime
            
            # Calculate inventory metrics
            inventory = self.current_inventory.get(symbol, {})
            mm_indicators['current_position'] = float(inventory.get('position', 0))
            mm_indicators['unrealized_pnl'] = float(inventory.get('unrealized_pnl', 0))
            
            return mm_indicators
            
        except Exception as e:
            self.logger.error(f"Error calculating market making indicators: {str(e)}")
            return {}
    
    async def _check_inventory_limits(self, symbol: str, signal_type: SignalType) -> bool:
        """Check if trade would exceed inventory limits"""
        try:
            inventory = self.current_inventory.get(symbol, {})
            current_position = float(inventory.get('position', 0))
            
            account_balance = await self._get_account_balance()
            max_inventory = float(account_balance) * self.max_inventory_pct
            
            # Check if adding position would exceed limits
            position_change = self.quote_size if signal_type == SignalType.BUY else -self.quote_size
            new_position = abs(current_position + position_change)
            
            return new_position <= max_inventory
            
        except Exception as e:
            self.logger.error(f"Error checking inventory limits: {str(e)}")
            return False
    
    async def _validate_spread_requirements(self, signal: TradingSignalCreate) -> bool:
        """Validate that spread requirements are met"""
        try:
            # Check minimum spread requirement
            active_quote = self.active_quotes.get(signal.symbol, {})
            bid_price = active_quote.get('bid_price', 0)
            ask_price = active_quote.get('ask_price', 0)
            
            if bid_price and ask_price:
                spread = ask_price - bid_price
                min_spread = self.min_spread_pips * 0.0001
                
                return spread >= min_spread
            
            return True  # No active quotes to compare
            
        except Exception as e:
            self.logger.error(f"Error validating spread requirements: {str(e)}")
            return False
    
    async def _validate_market_conditions(self, signal: TradingSignalCreate) -> bool:
        """Validate market conditions for market making"""
        try:
            # Avoid market making during high volatility events
            indicators = signal.indicators or {}
            
            # Check volatility
            atr = indicators.get('atr', 0)
            current_price = indicators.get('current_price', 0)
            
            if current_price > 0 and atr > 0:
                volatility_pct = (atr / current_price) * 100
                if volatility_pct > 5.0:  # Very high volatility
                    return False
            
            # Check for extreme RSI conditions
            rsi = indicators.get('rsi', 50)
            if rsi > 80 or rsi < 20:  # Extreme conditions
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating market conditions: {str(e)}")
            return False
    
    async def update_inventory(self, symbol: str, trade_size: float, trade_price: float) -> None:
        """Update inventory tracking after trade execution"""
        try:
            if symbol not in self.current_inventory:
                self.current_inventory[symbol] = {
                    'position': Decimal('0'),
                    'avg_price': Decimal('0'),
                    'unrealized_pnl': Decimal('0')
                }
            
            inventory = self.current_inventory[symbol]
            current_position = float(inventory['position'])
            current_avg_price = float(inventory['avg_price'])
            
            # Update position
            new_position = current_position + trade_size
            
            # Update average price
            if new_position != 0:
                total_cost = (current_position * current_avg_price) + (trade_size * trade_price)
                new_avg_price = total_cost / new_position
            else:
                new_avg_price = 0
            
            # Update inventory
            inventory['position'] = Decimal(str(new_position))
            inventory['avg_price'] = Decimal(str(new_avg_price))
            
            self.logger.info(f"Updated inventory for {symbol}: position={new_position}, avg_price={new_avg_price}")
            
        except Exception as e:
            self.logger.error(f"Error updating inventory: {str(e)}")
    
    async def get_strategy_metrics(self) -> Dict[str, Any]:
        """Get market making specific metrics"""
        try:
            base_metrics = await self.get_strategy_status()
            
            # Add market making specific metrics
            mm_metrics = {
                'total_inventory_value': sum(
                    float(inv['position']) * float(inv['avg_price']) 
                    for inv in self.current_inventory.values()
                ),
                'total_unrealized_pnl': sum(
                    float(inv['unrealized_pnl']) 
                    for inv in self.current_inventory.values()
                ),
                'active_quotes_count': len([
                    q for q in self.active_quotes.values() 
                    if q['bid_price'] and q['ask_price']
                ]),
                'avg_spread_pips': self._calculate_average_spread(),
                'inventory_by_symbol': {
                    symbol: {
                        'position': float(inv['position']),
                        'avg_price': float(inv['avg_price']),
                        'unrealized_pnl': float(inv['unrealized_pnl'])
                    }
                    for symbol, inv in self.current_inventory.items()
                }
            }
            
            base_metrics.update(mm_metrics)
            return base_metrics
            
        except Exception as e:
            self.logger.error(f"Error getting strategy metrics: {str(e)}")
            return await self.get_strategy_status()
    
    def _calculate_average_spread(self) -> float:
        """Calculate average spread across all symbols"""
        try:
            spreads = []
            for symbol, history in self.spread_history.items():
                if history:
                    recent_spreads = [entry['spread'] for entry in history[-10:]]  # Last 10 entries
                    if recent_spreads:
                        spreads.extend(recent_spreads)
            
            if spreads:
                return (sum(spreads) / len(spreads)) * 10000  # Convert to pips
            return 0.0
            
        except Exception as e:
            self.logger.error(f"Error calculating average spread: {str(e)}")
            return 0.0
