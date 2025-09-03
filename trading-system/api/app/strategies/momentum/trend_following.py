"""
Trend Following Strategy

This module implements a sophisticated trend following strategy using
multiple moving averages, trend strength indicators, and momentum confirmation.
"""

import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Any, Optional
import pandas as pd
import numpy as np

from app.strategies.base.strategy_base import BaseStrategy
from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate

logger = logging.getLogger(__name__)


class TrendFollowingStrategy(BaseStrategy):
    """
    Trend Following Strategy Implementation
    
    This strategy identifies and follows market trends using:
    - Multiple moving average crossovers
    - Trend strength confirmation with ADX
    - Momentum confirmation with MACD
    - Volume confirmation for signal validation
    """
    
    def __init__(self, strategy_config, db_session):
        super().__init__(strategy_config, db_session)
        
        # Strategy-specific parameters
        self.fast_ma_period = self.parameters.get('fast_ma_period', 12)
        self.slow_ma_period = self.parameters.get('slow_ma_period', 26)
        self.trend_ma_period = self.parameters.get('trend_ma_period', 50)
        self.adx_period = self.parameters.get('adx_period', 14)
        self.adx_threshold = self.parameters.get('adx_threshold', 25)
        self.volume_ma_period = self.parameters.get('volume_ma_period', 20)
        self.min_trend_strength = self.parameters.get('min_trend_strength', 0.6)
        
        # Trend state tracking
        self.trend_state = {}
        self.signal_cooldown = {}
        
    async def initialize(self) -> bool:
        """Initialize the trend following strategy"""
        try:
            self.logger.info(f"Initializing Trend Following Strategy: {self.name}")
            
            # Initialize trend state for each symbol
            for symbol in self.symbols:
                self.trend_state[symbol] = {
                    'current_trend': 'NEUTRAL',
                    'trend_strength': 0.0,
                    'trend_duration': 0,
                    'last_signal_time': None,
                    'consecutive_signals': 0
                }
                self.signal_cooldown[symbol] = datetime.min
            
            self.logger.info(f"Trend Following Strategy initialized for {len(self.symbols)} symbols")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing trend following strategy: {str(e)}")
            return False
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate trend following signals"""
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
                    
                    # Analyze trend and generate signals
                    signal = await self._analyze_trend_signal(symbol, timeframe, data, indicators)
                    if signal:
                        signals.append(signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating trend following signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update trend following indicators"""
        try:
            indicators = self._calculate_technical_indicators(data)
            
            # Add trend-specific indicators
            trend_indicators = self._calculate_trend_indicators(data)
            indicators.update(trend_indicators)
            
            # Update trend state
            await self._update_trend_state(symbol, indicators)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating trend indicators for {symbol}: {str(e)}")
            return {}
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate trend following signal"""
        try:
            # Check signal cooldown
            if not self._check_signal_cooldown(signal.symbol):
                return False
            
            # Validate trend strength
            if signal.symbol in self.trend_state:
                trend_strength = self.trend_state[signal.symbol]['trend_strength']
                if trend_strength < self.min_trend_strength:
                    return False
            
            # Validate signal confidence
            if signal.confidence < Decimal('0.6'):
                return False
            
            # Check for conflicting signals
            if not self._validate_trend_consistency(signal):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating trend signal: {str(e)}")
            return False
    
    def _calculate_trend_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate trend-specific indicators"""
        indicators = {}
        
        try:
            if len(data) < max(self.slow_ma_period, self.trend_ma_period, self.adx_period):
                return indicators
            
            # Moving averages
            fast_ma = data['close'].ewm(span=self.fast_ma_period).mean()
            slow_ma = data['close'].ewm(span=self.slow_ma_period).mean()
            trend_ma = data['close'].sma(self.trend_ma_period).mean()
            
            indicators['fast_ma'] = fast_ma.iloc[-1]
            indicators['slow_ma'] = slow_ma.iloc[-1]
            indicators['trend_ma'] = trend_ma.iloc[-1]
            
            # MA crossover signals
            indicators['ma_crossover'] = 1 if fast_ma.iloc[-1] > slow_ma.iloc[-1] else -1
            indicators['trend_alignment'] = 1 if data['close'].iloc[-1] > trend_ma.iloc[-1] else -1
            
            # ADX (Average Directional Index) for trend strength
            adx_data = self._calculate_adx(data, self.adx_period)
            indicators.update(adx_data)
            
            # Trend momentum
            price_momentum = (data['close'].iloc[-1] - data['close'].iloc[-10]) / data['close'].iloc[-10] * 100
            indicators['price_momentum'] = price_momentum
            
            # Volume trend
            volume_ma = data['volume'].rolling(self.volume_ma_period).mean()
            indicators['volume_ma'] = volume_ma.iloc[-1]
            indicators['volume_ratio'] = data['volume'].iloc[-1] / volume_ma.iloc[-1]
            
            # Trend strength composite score
            indicators['trend_strength'] = self._calculate_trend_strength(indicators)
            
        except Exception as e:
            self.logger.error(f"Error calculating trend indicators: {str(e)}")
        
        return indicators
    
    def _calculate_adx(self, data: pd.DataFrame, period: int) -> Dict[str, float]:
        """Calculate Average Directional Index (ADX)"""
        try:
            high = data['high']
            low = data['low']
            close = data['close']
            
            # True Range
            tr1 = high - low
            tr2 = np.abs(high - close.shift())
            tr3 = np.abs(low - close.shift())
            true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            
            # Directional Movement
            dm_plus = np.where((high - high.shift()) > (low.shift() - low), 
                              np.maximum(high - high.shift(), 0), 0)
            dm_minus = np.where((low.shift() - low) > (high - high.shift()), 
                               np.maximum(low.shift() - low, 0), 0)
            
            # Smoothed values
            tr_smooth = pd.Series(true_range).rolling(period).mean()
            dm_plus_smooth = pd.Series(dm_plus).rolling(period).mean()
            dm_minus_smooth = pd.Series(dm_minus).rolling(period).mean()
            
            # Directional Indicators
            di_plus = 100 * dm_plus_smooth / tr_smooth
            di_minus = 100 * dm_minus_smooth / tr_smooth
            
            # ADX calculation
            dx = 100 * np.abs(di_plus - di_minus) / (di_plus + di_minus)
            adx = dx.rolling(period).mean()
            
            return {
                'adx': adx.iloc[-1] if not pd.isna(adx.iloc[-1]) else 0,
                'di_plus': di_plus.iloc[-1] if not pd.isna(di_plus.iloc[-1]) else 0,
                'di_minus': di_minus.iloc[-1] if not pd.isna(di_minus.iloc[-1]) else 0
            }
            
        except Exception as e:
            self.logger.error(f"Error calculating ADX: {str(e)}")
            return {'adx': 0, 'di_plus': 0, 'di_minus': 0}
    
    def _calculate_trend_strength(self, indicators: Dict[str, float]) -> float:
        """Calculate composite trend strength score"""
        try:
            strength_factors = []
            
            # ADX strength (0-1 scale)
            adx_strength = min(indicators.get('adx', 0) / 50, 1.0)
            strength_factors.append(adx_strength * 0.3)
            
            # MA alignment strength
            ma_alignment = 1.0 if (indicators.get('ma_crossover', 0) == indicators.get('trend_alignment', 0)) else 0.0
            strength_factors.append(ma_alignment * 0.25)
            
            # MACD momentum strength
            macd_histogram = indicators.get('macd_histogram', 0)
            macd_strength = min(abs(macd_histogram) / 0.001, 1.0)  # Normalize MACD
            strength_factors.append(macd_strength * 0.2)
            
            # Price momentum strength
            price_momentum = abs(indicators.get('price_momentum', 0))
            momentum_strength = min(price_momentum / 5.0, 1.0)  # 5% = max strength
            strength_factors.append(momentum_strength * 0.15)
            
            # Volume confirmation
            volume_ratio = indicators.get('volume_ratio', 1.0)
            volume_strength = min(volume_ratio / 2.0, 1.0) if volume_ratio > 1.0 else 0.5
            strength_factors.append(volume_strength * 0.1)
            
            return sum(strength_factors)
            
        except Exception as e:
            self.logger.error(f"Error calculating trend strength: {str(e)}")
            return 0.0
    
    async def _analyze_trend_signal(
        self, 
        symbol: str, 
        timeframe: str, 
        data: pd.DataFrame, 
        indicators: Dict[str, float]
    ) -> Optional[TradingSignalCreate]:
        """Analyze trend and generate trading signal"""
        try:
            current_price = indicators.get('current_price', 0)
            if current_price == 0:
                return None
            
            # Check trend conditions
            trend_signal = self._identify_trend_signal(indicators)
            if not trend_signal:
                return None
            
            signal_type, confidence = trend_signal
            
            # Calculate target and stop loss prices
            atr = indicators.get('atr', current_price * 0.01)
            
            if signal_type == SignalType.BUY:
                target_price = current_price + (atr * 3)  # 3:1 risk-reward
                stop_loss_price = current_price - atr
            else:  # SELL
                target_price = current_price - (atr * 3)
                stop_loss_price = current_price + atr
            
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
            
            # Update signal cooldown
            self.signal_cooldown[symbol] = datetime.utcnow()
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Error analyzing trend signal for {symbol}: {str(e)}")
            return None
    
    def _identify_trend_signal(self, indicators: Dict[str, float]) -> Optional[tuple]:
        """Identify trend following signal"""
        try:
            # Get key indicators
            ma_crossover = indicators.get('ma_crossover', 0)
            trend_alignment = indicators.get('trend_alignment', 0)
            adx = indicators.get('adx', 0)
            di_plus = indicators.get('di_plus', 0)
            di_minus = indicators.get('di_minus', 0)
            macd = indicators.get('macd', 0)
            macd_signal = indicators.get('macd_signal', 0)
            volume_ratio = indicators.get('volume_ratio', 1.0)
            trend_strength = indicators.get('trend_strength', 0)
            
            # Check minimum trend strength
            if adx < self.adx_threshold or trend_strength < self.min_trend_strength:
                return None
            
            confidence_factors = []
            
            # Bullish trend signal
            if (ma_crossover > 0 and trend_alignment > 0 and 
                di_plus > di_minus and macd > macd_signal):
                
                # Calculate confidence
                confidence_factors.extend([
                    0.3 if ma_crossover > 0 else 0,
                    0.25 if trend_alignment > 0 else 0,
                    0.2 if di_plus > di_minus else 0,
                    0.15 if macd > macd_signal else 0,
                    0.1 if volume_ratio > 1.2 else 0.05
                ])
                
                confidence = sum(confidence_factors)
                return (SignalType.BUY, confidence)
            
            # Bearish trend signal
            elif (ma_crossover < 0 and trend_alignment < 0 and 
                  di_minus > di_plus and macd < macd_signal):
                
                # Calculate confidence
                confidence_factors.extend([
                    0.3 if ma_crossover < 0 else 0,
                    0.25 if trend_alignment < 0 else 0,
                    0.2 if di_minus > di_plus else 0,
                    0.15 if macd < macd_signal else 0,
                    0.1 if volume_ratio > 1.2 else 0.05
                ])
                
                confidence = sum(confidence_factors)
                return (SignalType.SELL, confidence)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error identifying trend signal: {str(e)}")
            return None
    
    async def _update_trend_state(self, symbol: str, indicators: Dict[str, float]) -> None:
        """Update trend state for symbol"""
        try:
            if symbol not in self.trend_state:
                return
            
            trend_strength = indicators.get('trend_strength', 0)
            ma_crossover = indicators.get('ma_crossover', 0)
            trend_alignment = indicators.get('trend_alignment', 0)
            
            # Determine current trend
            if ma_crossover > 0 and trend_alignment > 0:
                current_trend = 'BULLISH'
            elif ma_crossover < 0 and trend_alignment < 0:
                current_trend = 'BEARISH'
            else:
                current_trend = 'NEUTRAL'
            
            # Update trend state
            prev_trend = self.trend_state[symbol]['current_trend']
            self.trend_state[symbol].update({
                'current_trend': current_trend,
                'trend_strength': trend_strength,
                'trend_duration': self.trend_state[symbol]['trend_duration'] + 1 if current_trend == prev_trend else 1
            })
            
        except Exception as e:
            self.logger.error(f"Error updating trend state for {symbol}: {str(e)}")
    
    def _check_signal_cooldown(self, symbol: str) -> bool:
        """Check if signal cooldown period has passed"""
        try:
            if symbol not in self.signal_cooldown:
                return True
            
            cooldown_period = 300  # 5 minutes cooldown
            time_since_last = (datetime.utcnow() - self.signal_cooldown[symbol]).total_seconds()
            
            return time_since_last >= cooldown_period
            
        except Exception as e:
            self.logger.error(f"Error checking signal cooldown: {str(e)}")
            return True
    
    def _validate_trend_consistency(self, signal: TradingSignalCreate) -> bool:
        """Validate signal consistency with current trend"""
        try:
            if signal.symbol not in self.trend_state:
                return True
            
            current_trend = self.trend_state[signal.symbol]['current_trend']
            
            # Check signal-trend alignment
            if signal.signal_type == SignalType.BUY and current_trend != 'BULLISH':
                return False
            elif signal.signal_type == SignalType.SELL and current_trend != 'BEARISH':
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating trend consistency: {str(e)}")
            return True
