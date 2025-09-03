"""
Breakout Detection Strategy

This module implements a sophisticated breakout detection strategy using
support/resistance levels, volume confirmation, and volatility analysis.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np

from app.strategies.base.strategy_base import BaseStrategy
from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate

logger = logging.getLogger(__name__)


class BreakoutDetectionStrategy(BaseStrategy):
    """
    Breakout Detection Strategy Implementation
    
    This strategy identifies and trades breakouts from key levels using:
    - Dynamic support and resistance level detection
    - Volume confirmation for breakout validation
    - Volatility analysis for breakout strength
    - False breakout filtering mechanisms
    """
    
    def __init__(self, strategy_config, db_session):
        super().__init__(strategy_config, db_session)
        
        # Strategy-specific parameters
        self.lookback_period = self.parameters.get('lookback_period', 20)
        self.min_volume_ratio = self.parameters.get('min_volume_ratio', 1.5)
        self.volatility_threshold = self.parameters.get('volatility_threshold', 0.02)
        self.level_strength_threshold = self.parameters.get('level_strength_threshold', 3)
        self.breakout_confirmation_bars = self.parameters.get('breakout_confirmation_bars', 2)
        self.false_breakout_filter = self.parameters.get('false_breakout_filter', True)
        
        # Breakout state tracking
        self.support_resistance_levels = {}
        self.breakout_history = {}
        self.pending_breakouts = {}
        
    async def initialize(self) -> bool:
        """Initialize the breakout detection strategy"""
        try:
            self.logger.info(f"Initializing Breakout Detection Strategy: {self.name}")
            
            # Initialize tracking for each symbol
            for symbol in self.symbols:
                self.support_resistance_levels[symbol] = {
                    'support_levels': [],
                    'resistance_levels': [],
                    'last_update': datetime.min
                }
                self.breakout_history[symbol] = []
                self.pending_breakouts[symbol] = []
            
            self.logger.info(f"Breakout Detection Strategy initialized for {len(self.symbols)} symbols")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing breakout detection strategy: {str(e)}")
            return False
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate breakout detection signals"""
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
                    
                    # Analyze breakout and generate signals
                    signal = await self._analyze_breakout_signal(symbol, timeframe, data, indicators)
                    if signal:
                        signals.append(signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating breakout detection signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update breakout detection indicators"""
        try:
            indicators = self._calculate_technical_indicators(data)
            
            # Add breakout-specific indicators
            breakout_indicators = self._calculate_breakout_indicators(data)
            indicators.update(breakout_indicators)
            
            # Update support/resistance levels
            await self._update_support_resistance_levels(symbol, data)
            
            # Update breakout analysis
            await self._update_breakout_analysis(symbol, data, indicators)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating breakout indicators for {symbol}: {str(e)}")
            return {}
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate breakout detection signal"""
        try:
            # Validate volume confirmation
            if not self._validate_volume_confirmation(signal):
                return False
            
            # Validate breakout strength
            if not self._validate_breakout_strength(signal):
                return False
            
            # Check for false breakout patterns
            if self.false_breakout_filter and self._is_false_breakout(signal):
                return False
            
            # Validate signal confidence
            if signal.confidence < Decimal('0.65'):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating breakout signal: {str(e)}")
            return False
    
    def _calculate_breakout_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate breakout-specific indicators"""
        indicators = {}
        
        try:
            if len(data) < self.lookback_period:
                return indicators
            
            # Price range analysis
            high_max = data['high'].rolling(self.lookback_period).max()
            low_min = data['low'].rolling(self.lookback_period).min()
            price_range = high_max - low_min
            
            indicators['range_high'] = high_max.iloc[-1]
            indicators['range_low'] = low_min.iloc[-1]
            indicators['price_range'] = price_range.iloc[-1]
            
            # Volatility measures
            returns = data['close'].pct_change()
            volatility = returns.rolling(self.lookback_period).std()
            indicators['volatility'] = volatility.iloc[-1]
            
            # Volume analysis
            volume_ma = data['volume'].rolling(self.lookback_period).mean()
            indicators['volume_ma'] = volume_ma.iloc[-1]
            indicators['volume_ratio'] = data['volume'].iloc[-1] / volume_ma.iloc[-1]
            
            # Breakout proximity
            current_price = data['close'].iloc[-1]
            distance_to_high = (high_max.iloc[-1] - current_price) / current_price
            distance_to_low = (current_price - low_min.iloc[-1]) / current_price
            
            indicators['distance_to_high'] = distance_to_high
            indicators['distance_to_low'] = distance_to_low
            
            # Consolidation detection
            consolidation_score = self._calculate_consolidation_score(data)
            indicators['consolidation_score'] = consolidation_score
            
            # Momentum indicators for breakout confirmation
            roc = (current_price - data['close'].iloc[-5]) / data['close'].iloc[-5] * 100
            indicators['rate_of_change'] = roc
            
        except Exception as e:
            self.logger.error(f"Error calculating breakout indicators: {str(e)}")
        
        return indicators
    
    def _calculate_consolidation_score(self, data: pd.DataFrame) -> float:
        """Calculate consolidation score (0-1, higher = more consolidated)"""
        try:
            if len(data) < self.lookback_period:
                return 0.0
            
            # Calculate price range compression
            recent_range = data['high'].iloc[-5:].max() - data['low'].iloc[-5:].min()
            historical_range = data['high'].rolling(self.lookback_period).max().iloc[-1] - data['low'].rolling(self.lookback_period).min().iloc[-1]
            
            range_compression = 1 - (recent_range / historical_range) if historical_range > 0 else 0
            
            # Calculate volatility compression
            recent_volatility = data['close'].pct_change().iloc[-5:].std()
            historical_volatility = data['close'].pct_change().rolling(self.lookback_period).std().iloc[-1]
            
            volatility_compression = 1 - (recent_volatility / historical_volatility) if historical_volatility > 0 else 0
            
            # Combine scores
            consolidation_score = (range_compression + volatility_compression) / 2
            return min(max(consolidation_score, 0.0), 1.0)
            
        except Exception as e:
            self.logger.error(f"Error calculating consolidation score: {str(e)}")
            return 0.0
    
    async def _update_support_resistance_levels(self, symbol: str, data: pd.DataFrame) -> None:
        """Update support and resistance levels for symbol"""
        try:
            if len(data) < self.lookback_period:
                return
            
            # Find pivot points
            support_levels, resistance_levels = self._find_pivot_levels(data)
            
            # Update levels with strength calculation
            self.support_resistance_levels[symbol] = {
                'support_levels': self._calculate_level_strength(support_levels, data, 'support'),
                'resistance_levels': self._calculate_level_strength(resistance_levels, data, 'resistance'),
                'last_update': datetime.utcnow()
            }
            
        except Exception as e:
            self.logger.error(f"Error updating support/resistance levels for {symbol}: {str(e)}")
    
    def _find_pivot_levels(self, data: pd.DataFrame) -> Tuple[List[float], List[float]]:
        """Find pivot support and resistance levels"""
        try:
            support_levels = []
            resistance_levels = []
            
            # Use a sliding window to find local minima and maxima
            window = 5
            
            for i in range(window, len(data) - window):
                # Check for local minimum (support)
                if (data['low'].iloc[i] == data['low'].iloc[i-window:i+window+1].min()):
                    support_levels.append(data['low'].iloc[i])
                
                # Check for local maximum (resistance)
                if (data['high'].iloc[i] == data['high'].iloc[i-window:i+window+1].max()):
                    resistance_levels.append(data['high'].iloc[i])
            
            # Remove duplicate levels (within 0.1% of each other)
            support_levels = self._remove_duplicate_levels(support_levels)
            resistance_levels = self._remove_duplicate_levels(resistance_levels)
            
            return support_levels, resistance_levels
            
        except Exception as e:
            self.logger.error(f"Error finding pivot levels: {str(e)}")
            return [], []
    
    def _remove_duplicate_levels(self, levels: List[float]) -> List[float]:
        """Remove duplicate levels within 0.1% of each other"""
        if not levels:
            return []
        
        unique_levels = []
        sorted_levels = sorted(levels)
        
        for level in sorted_levels:
            is_duplicate = False
            for existing_level in unique_levels:
                if abs(level - existing_level) / existing_level < 0.001:  # 0.1%
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_levels.append(level)
        
        return unique_levels
    
    def _calculate_level_strength(self, levels: List[float], data: pd.DataFrame, level_type: str) -> List[Dict]:
        """Calculate strength of support/resistance levels"""
        level_data = []
        
        try:
            for level in levels:
                touches = 0
                bounces = 0
                
                # Count touches and bounces
                for i in range(len(data)):
                    price_range = data['high'].iloc[i] - data['low'].iloc[i]
                    tolerance = price_range * 0.002  # 0.2% tolerance
                    
                    if level_type == 'support':
                        if abs(data['low'].iloc[i] - level) <= tolerance:
                            touches += 1
                            # Check for bounce (close higher than low)
                            if data['close'].iloc[i] > data['low'].iloc[i]:
                                bounces += 1
                    else:  # resistance
                        if abs(data['high'].iloc[i] - level) <= tolerance:
                            touches += 1
                            # Check for rejection (close lower than high)
                            if data['close'].iloc[i] < data['high'].iloc[i]:
                                bounces += 1
                
                strength = touches + (bounces * 0.5)  # Bounces are worth more
                
                level_data.append({
                    'level': level,
                    'strength': strength,
                    'touches': touches,
                    'bounces': bounces
                })
        
        except Exception as e:
            self.logger.error(f"Error calculating level strength: {str(e)}")
        
        return sorted(level_data, key=lambda x: x['strength'], reverse=True)
    
    async def _update_breakout_analysis(self, symbol: str, data: pd.DataFrame, indicators: Dict[str, float]) -> None:
        """Update breakout analysis for symbol"""
        try:
            current_price = indicators.get('current_price', 0)
            if current_price == 0:
                return
            
            # Check for potential breakouts
            levels = self.support_resistance_levels.get(symbol, {})
            support_levels = levels.get('support_levels', [])
            resistance_levels = levels.get('resistance_levels', [])
            
            # Analyze breakout potential
            for level_data in resistance_levels[:3]:  # Top 3 resistance levels
                level = level_data['level']
                if current_price > level * 1.001:  # 0.1% above resistance
                    await self._record_potential_breakout(symbol, 'resistance', level_data, indicators)
            
            for level_data in support_levels[:3]:  # Top 3 support levels
                level = level_data['level']
                if current_price < level * 0.999:  # 0.1% below support
                    await self._record_potential_breakout(symbol, 'support', level_data, indicators)
            
        except Exception as e:
            self.logger.error(f"Error updating breakout analysis for {symbol}: {str(e)}")
    
    async def _record_potential_breakout(self, symbol: str, level_type: str, level_data: Dict, indicators: Dict[str, float]) -> None:
        """Record potential breakout for further analysis"""
        try:
            breakout_data = {
                'timestamp': datetime.utcnow(),
                'level_type': level_type,
                'level': level_data['level'],
                'level_strength': level_data['strength'],
                'current_price': indicators.get('current_price', 0),
                'volume_ratio': indicators.get('volume_ratio', 1.0),
                'volatility': indicators.get('volatility', 0),
                'confirmed': False
            }
            
            # Add to pending breakouts
            if symbol not in self.pending_breakouts:
                self.pending_breakouts[symbol] = []
            
            self.pending_breakouts[symbol].append(breakout_data)
            
            # Keep only recent pending breakouts
            cutoff_time = datetime.utcnow() - timedelta(hours=1)
            self.pending_breakouts[symbol] = [
                b for b in self.pending_breakouts[symbol] 
                if b['timestamp'] > cutoff_time
            ]
            
        except Exception as e:
            self.logger.error(f"Error recording potential breakout: {str(e)}")
    
    async def _analyze_breakout_signal(
        self, 
        symbol: str, 
        timeframe: str, 
        data: pd.DataFrame, 
        indicators: Dict[str, float]
    ) -> Optional[TradingSignalCreate]:
        """Analyze breakout and generate trading signal"""
        try:
            current_price = indicators.get('current_price', 0)
            if current_price == 0:
                return None
            
            # Check for confirmed breakouts
            breakout_signal = self._identify_breakout_signal(symbol, indicators)
            if not breakout_signal:
                return None
            
            signal_type, confidence, breakout_level = breakout_signal
            
            # Calculate target and stop loss prices
            atr = indicators.get('atr', current_price * 0.01)
            level_distance = abs(current_price - breakout_level)
            
            if signal_type == SignalType.BUY:
                target_price = current_price + max(atr * 2, level_distance * 1.5)
                stop_loss_price = breakout_level - (atr * 0.5)  # Just below breakout level
            else:  # SELL
                target_price = current_price - max(atr * 2, level_distance * 1.5)
                stop_loss_price = breakout_level + (atr * 0.5)  # Just above breakout level
            
            # Create signal
            signal = self._create_signal(
                symbol=symbol,
                signal_type=signal_type,
                current_price=current_price,
                confidence=confidence,
                timeframe=timeframe,
                indicators=indicators,
                target_price=target_price,
                stop_loss_price=stop_loss_price
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Error analyzing breakout signal for {symbol}: {str(e)}")
            return None
    
    def _identify_breakout_signal(self, symbol: str, indicators: Dict[str, float]) -> Optional[Tuple[SignalType, float, float]]:
        """Identify breakout signal"""
        try:
            current_price = indicators.get('current_price', 0)
            volume_ratio = indicators.get('volume_ratio', 1.0)
            volatility = indicators.get('volatility', 0)
            consolidation_score = indicators.get('consolidation_score', 0)
            
            # Check volume confirmation
            if volume_ratio < self.min_volume_ratio:
                return None
            
            # Check volatility threshold
            if volatility < self.volatility_threshold:
                return None
            
            # Get support/resistance levels
            levels = self.support_resistance_levels.get(symbol, {})
            resistance_levels = levels.get('resistance_levels', [])
            support_levels = levels.get('support_levels', [])
            
            confidence_factors = []
            
            # Check for resistance breakout (bullish)
            for level_data in resistance_levels:
                level = level_data['level']
                strength = level_data['strength']
                
                if (current_price > level * 1.002 and  # 0.2% above resistance
                    strength >= self.level_strength_threshold):
                    
                    # Calculate confidence
                    confidence_factors.extend([
                        0.3 if volume_ratio > 2.0 else 0.2,  # Volume confirmation
                        0.25 if strength >= 5 else 0.15,     # Level strength
                        0.2 if consolidation_score > 0.6 else 0.1,  # Prior consolidation
                        0.15 if volatility > self.volatility_threshold * 1.5 else 0.1,  # Volatility
                        0.1  # Base confidence for breakout
                    ])
                    
                    confidence = sum(confidence_factors)
                    return (SignalType.BUY, confidence, level)
            
            # Check for support breakdown (bearish)
            for level_data in support_levels:
                level = level_data['level']
                strength = level_data['strength']
                
                if (current_price < level * 0.998 and  # 0.2% below support
                    strength >= self.level_strength_threshold):
                    
                    # Calculate confidence
                    confidence_factors.extend([
                        0.3 if volume_ratio > 2.0 else 0.2,  # Volume confirmation
                        0.25 if strength >= 5 else 0.15,     # Level strength
                        0.2 if consolidation_score > 0.6 else 0.1,  # Prior consolidation
                        0.15 if volatility > self.volatility_threshold * 1.5 else 0.1,  # Volatility
                        0.1  # Base confidence for breakout
                    ])
                    
                    confidence = sum(confidence_factors)
                    return (SignalType.SELL, confidence, level)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error identifying breakout signal: {str(e)}")
            return None
    
    def _validate_volume_confirmation(self, signal: TradingSignalCreate) -> bool:
        """Validate volume confirmation for breakout"""
        try:
            volume_ratio = signal.indicators.get('volume_ratio', 1.0)
            return volume_ratio >= self.min_volume_ratio
            
        except Exception as e:
            self.logger.error(f"Error validating volume confirmation: {str(e)}")
            return False
    
    def _validate_breakout_strength(self, signal: TradingSignalCreate) -> bool:
        """Validate breakout strength"""
        try:
            volatility = signal.indicators.get('volatility', 0)
            consolidation_score = signal.indicators.get('consolidation_score', 0)
            
            # Require minimum volatility and prior consolidation
            return (volatility >= self.volatility_threshold and 
                   consolidation_score >= 0.4)
            
        except Exception as e:
            self.logger.error(f"Error validating breakout strength: {str(e)}")
            return False
    
    def _is_false_breakout(self, signal: TradingSignalCreate) -> bool:
        """Check for false breakout patterns"""
        try:
            # Check recent breakout history for the symbol
            symbol = signal.symbol
            if symbol not in self.breakout_history:
                return False
            
            # Look for recent failed breakouts in the same direction
            recent_cutoff = datetime.utcnow() - timedelta(hours=4)
            recent_breakouts = [
                b for b in self.breakout_history[symbol] 
                if b['timestamp'] > recent_cutoff and b['signal_type'] == signal.signal_type
            ]
            
            # If there were recent failed breakouts, be more cautious
            if len(recent_breakouts) >= 2:
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error checking false breakout: {str(e)}")
            return False
