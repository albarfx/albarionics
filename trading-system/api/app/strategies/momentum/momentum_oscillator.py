"""
Momentum Oscillator Strategy

This module implements a sophisticated momentum oscillator strategy using
RSI, Stochastic, Williams %R, and custom momentum indicators.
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


class MomentumOscillatorStrategy(BaseStrategy):
    """
    Momentum Oscillator Strategy Implementation
    
    This strategy uses multiple momentum oscillators to identify:
    - Overbought and oversold conditions
    - Momentum divergences
    - Oscillator convergence/divergence signals
    - Multi-timeframe momentum alignment
    """
    
    def __init__(self, strategy_config, db_session):
        super().__init__(strategy_config, db_session)
        
        # Strategy-specific parameters
        self.rsi_period = self.parameters.get('rsi_period', 14)
        self.rsi_overbought = self.parameters.get('rsi_overbought', 70)
        self.rsi_oversold = self.parameters.get('rsi_oversold', 30)
        self.stoch_k_period = self.parameters.get('stoch_k_period', 14)
        self.stoch_d_period = self.parameters.get('stoch_d_period', 3)
        self.williams_period = self.parameters.get('williams_period', 14)
        self.momentum_period = self.parameters.get('momentum_period', 10)
        self.divergence_lookback = self.parameters.get('divergence_lookback', 20)
        self.min_oscillator_agreement = self.parameters.get('min_oscillator_agreement', 0.7)
        
        # Momentum state tracking
        self.momentum_state = {}
        self.divergence_history = {}
        self.oscillator_signals = {}
        
    async def initialize(self) -> bool:
        """Initialize the momentum oscillator strategy"""
        try:
            self.logger.info(f"Initializing Momentum Oscillator Strategy: {self.name}")
            
            # Initialize tracking for each symbol
            for symbol in self.symbols:
                self.momentum_state[symbol] = {
                    'current_momentum': 'NEUTRAL',
                    'momentum_strength': 0.0,
                    'oscillator_readings': {},
                    'last_signal_time': None
                }
                self.divergence_history[symbol] = []
                self.oscillator_signals[symbol] = []
            
            self.logger.info(f"Momentum Oscillator Strategy initialized for {len(self.symbols)} symbols")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing momentum oscillator strategy: {str(e)}")
            return False
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate momentum oscillator signals"""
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
                    
                    # Analyze momentum and generate signals
                    signal = await self._analyze_momentum_signal(symbol, timeframe, data, indicators)
                    if signal:
                        signals.append(signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating momentum oscillator signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update momentum oscillator indicators"""
        try:
            indicators = self._calculate_technical_indicators(data)
            
            # Add momentum-specific indicators
            momentum_indicators = self._calculate_momentum_indicators(data)
            indicators.update(momentum_indicators)
            
            # Update momentum state
            await self._update_momentum_state(symbol, indicators)
            
            # Check for divergences
            await self._check_divergences(symbol, data, indicators)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating momentum indicators for {symbol}: {str(e)}")
            return {}
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate momentum oscillator signal"""
        try:
            # Validate oscillator agreement
            if not self._validate_oscillator_agreement(signal):
                return False
            
            # Validate momentum strength
            if not self._validate_momentum_strength(signal):
                return False
            
            # Check for conflicting signals
            if not self._validate_signal_consistency(signal):
                return False
            
            # Validate signal confidence
            if signal.confidence < Decimal('0.6'):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating momentum signal: {str(e)}")
            return False
    
    def _calculate_momentum_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate momentum oscillator indicators"""
        indicators = {}
        
        try:
            if len(data) < max(self.rsi_period, self.stoch_k_period, self.williams_period):
                return indicators
            
            # RSI (Relative Strength Index)
            rsi = self._calculate_rsi(data['close'], self.rsi_period)
            indicators['rsi'] = rsi.iloc[-1] if not pd.isna(rsi.iloc[-1]) else 50
            
            # Stochastic Oscillator
            stoch_k, stoch_d = self._calculate_stochastic(data, self.stoch_k_period, self.stoch_d_period)
            indicators['stoch_k'] = stoch_k.iloc[-1] if not pd.isna(stoch_k.iloc[-1]) else 50
            indicators['stoch_d'] = stoch_d.iloc[-1] if not pd.isna(stoch_d.iloc[-1]) else 50
            
            # Williams %R
            williams_r = self._calculate_williams_r(data, self.williams_period)
            indicators['williams_r'] = williams_r.iloc[-1] if not pd.isna(williams_r.iloc[-1]) else -50
            
            # Rate of Change (ROC)
            roc = self._calculate_roc(data['close'], self.momentum_period)
            indicators['roc'] = roc.iloc[-1] if not pd.isna(roc.iloc[-1]) else 0
            
            # Commodity Channel Index (CCI)
            cci = self._calculate_cci(data, 20)
            indicators['cci'] = cci.iloc[-1] if not pd.isna(cci.iloc[-1]) else 0
            
            # Money Flow Index (MFI)
            mfi = self._calculate_mfi(data, 14)
            indicators['mfi'] = mfi.iloc[-1] if not pd.isna(mfi.iloc[-1]) else 50
            
            # Momentum composite score
            indicators['momentum_score'] = self._calculate_momentum_score(indicators)
            
            # Oscillator extremes
            indicators['extreme_overbought'] = self._is_extreme_overbought(indicators)
            indicators['extreme_oversold'] = self._is_extreme_oversold(indicators)
            
        except Exception as e:
            self.logger.error(f"Error calculating momentum indicators: {str(e)}")
        
        return indicators
    
    def _calculate_rsi(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate Relative Strength Index"""
        try:
            delta = prices.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            return rsi
        except Exception as e:
            self.logger.error(f"Error calculating RSI: {str(e)}")
            return pd.Series([50] * len(prices), index=prices.index)
    
    def _calculate_stochastic(self, data: pd.DataFrame, k_period: int, d_period: int) -> Tuple[pd.Series, pd.Series]:
        """Calculate Stochastic Oscillator"""
        try:
            low_min = data['low'].rolling(window=k_period).min()
            high_max = data['high'].rolling(window=k_period).max()
            
            k_percent = 100 * ((data['close'] - low_min) / (high_max - low_min))
            d_percent = k_percent.rolling(window=d_period).mean()
            
            return k_percent, d_percent
        except Exception as e:
            self.logger.error(f"Error calculating Stochastic: {str(e)}")
            return pd.Series([50] * len(data), index=data.index), pd.Series([50] * len(data), index=data.index)
    
    def _calculate_williams_r(self, data: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Williams %R"""
        try:
            high_max = data['high'].rolling(window=period).max()
            low_min = data['low'].rolling(window=period).min()
            
            williams_r = -100 * ((high_max - data['close']) / (high_max - low_min))
            return williams_r
        except Exception as e:
            self.logger.error(f"Error calculating Williams %R: {str(e)}")
            return pd.Series([-50] * len(data), index=data.index)
    
    def _calculate_roc(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate Rate of Change"""
        try:
            roc = ((prices - prices.shift(period)) / prices.shift(period)) * 100
            return roc
        except Exception as e:
            self.logger.error(f"Error calculating ROC: {str(e)}")
            return pd.Series([0] * len(prices), index=prices.index)
    
    def _calculate_cci(self, data: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Commodity Channel Index"""
        try:
            typical_price = (data['high'] + data['low'] + data['close']) / 3
            sma = typical_price.rolling(window=period).mean()
            mean_deviation = typical_price.rolling(window=period).apply(
                lambda x: np.mean(np.abs(x - x.mean()))
            )
            
            cci = (typical_price - sma) / (0.015 * mean_deviation)
            return cci
        except Exception as e:
            self.logger.error(f"Error calculating CCI: {str(e)}")
            return pd.Series([0] * len(data), index=data.index)
    
    def _calculate_mfi(self, data: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Money Flow Index"""
        try:
            typical_price = (data['high'] + data['low'] + data['close']) / 3
            money_flow = typical_price * data['volume']
            
            positive_flow = money_flow.where(typical_price > typical_price.shift(), 0)
            negative_flow = money_flow.where(typical_price < typical_price.shift(), 0)
            
            positive_mf = positive_flow.rolling(window=period).sum()
            negative_mf = negative_flow.rolling(window=period).sum()
            
            mfi = 100 - (100 / (1 + (positive_mf / negative_mf)))
            return mfi
        except Exception as e:
            self.logger.error(f"Error calculating MFI: {str(e)}")
            return pd.Series([50] * len(data), index=data.index)
    
    def _calculate_momentum_score(self, indicators: Dict[str, float]) -> float:
        """Calculate composite momentum score (-1 to 1)"""
        try:
            scores = []
            
            # RSI score
            rsi = indicators.get('rsi', 50)
            if rsi > self.rsi_overbought:
                scores.append(-1)
            elif rsi < self.rsi_oversold:
                scores.append(1)
            else:
                scores.append((50 - rsi) / 50)  # Normalize to -1 to 1
            
            # Stochastic score
            stoch_k = indicators.get('stoch_k', 50)
            if stoch_k > 80:
                scores.append(-1)
            elif stoch_k < 20:
                scores.append(1)
            else:
                scores.append((50 - stoch_k) / 50)
            
            # Williams %R score
            williams_r = indicators.get('williams_r', -50)
            if williams_r > -20:
                scores.append(-1)
            elif williams_r < -80:
                scores.append(1)
            else:
                scores.append((-50 - williams_r) / 50)
            
            # ROC score
            roc = indicators.get('roc', 0)
            roc_score = max(min(roc / 5, 1), -1)  # Normalize to -1 to 1
            scores.append(roc_score)
            
            # CCI score
            cci = indicators.get('cci', 0)
            if cci > 100:
                scores.append(-1)
            elif cci < -100:
                scores.append(1)
            else:
                scores.append(-cci / 100)
            
            return sum(scores) / len(scores)
            
        except Exception as e:
            self.logger.error(f"Error calculating momentum score: {str(e)}")
            return 0.0
    
    def _is_extreme_overbought(self, indicators: Dict[str, float]) -> bool:
        """Check if multiple oscillators show extreme overbought conditions"""
        try:
            overbought_count = 0
            total_oscillators = 0
            
            # RSI
            if indicators.get('rsi', 50) > self.rsi_overbought:
                overbought_count += 1
            total_oscillators += 1
            
            # Stochastic
            if indicators.get('stoch_k', 50) > 80:
                overbought_count += 1
            total_oscillators += 1
            
            # Williams %R
            if indicators.get('williams_r', -50) > -20:
                overbought_count += 1
            total_oscillators += 1
            
            # CCI
            if indicators.get('cci', 0) > 100:
                overbought_count += 1
            total_oscillators += 1
            
            # MFI
            if indicators.get('mfi', 50) > 80:
                overbought_count += 1
            total_oscillators += 1
            
            return (overbought_count / total_oscillators) >= self.min_oscillator_agreement
            
        except Exception as e:
            self.logger.error(f"Error checking extreme overbought: {str(e)}")
            return False
    
    def _is_extreme_oversold(self, indicators: Dict[str, float]) -> bool:
        """Check if multiple oscillators show extreme oversold conditions"""
        try:
            oversold_count = 0
            total_oscillators = 0
            
            # RSI
            if indicators.get('rsi', 50) < self.rsi_oversold:
                oversold_count += 1
            total_oscillators += 1
            
            # Stochastic
            if indicators.get('stoch_k', 50) < 20:
                oversold_count += 1
            total_oscillators += 1
            
            # Williams %R
            if indicators.get('williams_r', -50) < -80:
                oversold_count += 1
            total_oscillators += 1
            
            # CCI
            if indicators.get('cci', 0) < -100:
                oversold_count += 1
            total_oscillators += 1
            
            # MFI
            if indicators.get('mfi', 50) < 20:
                oversold_count += 1
            total_oscillators += 1
            
            return (oversold_count / total_oscillators) >= self.min_oscillator_agreement
            
        except Exception as e:
            self.logger.error(f"Error checking extreme oversold: {str(e)}")
            return False
    
    async def _update_momentum_state(self, symbol: str, indicators: Dict[str, float]) -> None:
        """Update momentum state for symbol"""
        try:
            if symbol not in self.momentum_state:
                return
            
            momentum_score = indicators.get('momentum_score', 0)
            extreme_overbought = indicators.get('extreme_overbought', False)
            extreme_oversold = indicators.get('extreme_oversold', False)
            
            # Determine current momentum
            if extreme_overbought:
                current_momentum = 'EXTREME_OVERBOUGHT'
            elif extreme_oversold:
                current_momentum = 'EXTREME_OVERSOLD'
            elif momentum_score > 0.3:
                current_momentum = 'BULLISH'
            elif momentum_score < -0.3:
                current_momentum = 'BEARISH'
            else:
                current_momentum = 'NEUTRAL'
            
            # Update momentum state
            self.momentum_state[symbol].update({
                'current_momentum': current_momentum,
                'momentum_strength': abs(momentum_score),
                'oscillator_readings': {
                    'rsi': indicators.get('rsi', 50),
                    'stoch_k': indicators.get('stoch_k', 50),
                    'williams_r': indicators.get('williams_r', -50),
                    'cci': indicators.get('cci', 0),
                    'mfi': indicators.get('mfi', 50)
                }
            })
            
        except Exception as e:
            self.logger.error(f"Error updating momentum state for {symbol}: {str(e)}")
    
    async def _check_divergences(self, symbol: str, data: pd.DataFrame, indicators: Dict[str, float]) -> None:
        """Check for momentum divergences"""
        try:
            if len(data) < self.divergence_lookback:
                return
            
            # Get recent price and oscillator data
            recent_data = data.tail(self.divergence_lookback)
            current_price = indicators.get('current_price', 0)
            current_rsi = indicators.get('rsi', 50)
            
            # Find price highs and lows
            price_highs = recent_data['high'].rolling(5).max()
            price_lows = recent_data['low'].rolling(5).min()
            
            # Check for bullish divergence (price makes lower low, RSI makes higher low)
            if len(price_lows) >= 2:
                recent_low = price_lows.iloc[-1]
                prev_low = price_lows.iloc[-10] if len(price_lows) >= 10 else price_lows.iloc[0]
                
                if recent_low < prev_low and current_rsi > 35:  # Price lower, RSI higher
                    await self._record_divergence(symbol, 'bullish', current_price, current_rsi)
            
            # Check for bearish divergence (price makes higher high, RSI makes lower high)
            if len(price_highs) >= 2:
                recent_high = price_highs.iloc[-1]
                prev_high = price_highs.iloc[-10] if len(price_highs) >= 10 else price_highs.iloc[0]
                
                if recent_high > prev_high and current_rsi < 65:  # Price higher, RSI lower
                    await self._record_divergence(symbol, 'bearish', current_price, current_rsi)
            
        except Exception as e:
            self.logger.error(f"Error checking divergences for {symbol}: {str(e)}")
    
    async def _record_divergence(self, symbol: str, divergence_type: str, price: float, rsi: float) -> None:
        """Record momentum divergence"""
        try:
            divergence_data = {
                'timestamp': datetime.utcnow(),
                'type': divergence_type,
                'price': price,
                'rsi': rsi,
                'confirmed': False
            }
            
            if symbol not in self.divergence_history:
                self.divergence_history[symbol] = []
            
            self.divergence_history[symbol].append(divergence_data)
            
            # Keep only recent divergences
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            self.divergence_history[symbol] = [
                d for d in self.divergence_history[symbol] 
                if d['timestamp'] > cutoff_time
            ]
            
        except Exception as e:
            self.logger.error(f"Error recording divergence: {str(e)}")
    
    async def _analyze_momentum_signal(
        self, 
        symbol: str, 
        timeframe: str, 
        data: pd.DataFrame, 
        indicators: Dict[str, float]
    ) -> Optional[TradingSignalCreate]:
        """Analyze momentum and generate trading signal"""
        try:
            current_price = indicators.get('current_price', 0)
            if current_price == 0:
                return None
            
            # Check for momentum signals
            momentum_signal = self._identify_momentum_signal(symbol, indicators)
            if not momentum_signal:
                return None
            
            signal_type, confidence = momentum_signal
            
            # Calculate target and stop loss prices
            atr = indicators.get('atr', current_price * 0.01)
            
            if signal_type == SignalType.BUY:
                target_price = current_price + (atr * 2.5)
                stop_loss_price = current_price - (atr * 1.5)
            else:  # SELL
                target_price = current_price - (atr * 2.5)
                stop_loss_price = current_price + (atr * 1.5)
            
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
            self.logger.error(f"Error analyzing momentum signal for {symbol}: {str(e)}")
            return None
    
    def _identify_momentum_signal(self, symbol: str, indicators: Dict[str, float]) -> Optional[Tuple[SignalType, float]]:
        """Identify momentum oscillator signal"""
        try:
            momentum_score = indicators.get('momentum_score', 0)
            extreme_overbought = indicators.get('extreme_overbought', False)
            extreme_oversold = indicators.get('extreme_oversold', False)
            
            confidence_factors = []
            
            # Oversold bounce signal (bullish)
            if extreme_oversold and momentum_score > -0.8:
                confidence_factors.extend([
                    0.4,  # Extreme oversold condition
                    0.2 if momentum_score > -0.5 else 0.1,  # Momentum improvement
                    0.2 if self._has_recent_divergence(symbol, 'bullish') else 0,  # Bullish divergence
                    0.1,  # Base confidence
                    0.1 if indicators.get('volume_ratio', 1.0) > 1.2 else 0  # Volume confirmation
                ])
                
                confidence = sum(confidence_factors)
                return (SignalType.BUY, confidence)
            
            # Overbought reversal signal (bearish)
            elif extreme_overbought and momentum_score < 0.8:
                confidence_factors.extend([
                    0.4,  # Extreme overbought condition
                    0.2 if momentum_score < 0.5 else 0.1,  # Momentum deterioration
                    0.2 if self._has_recent_divergence(symbol, 'bearish') else 0,  # Bearish divergence
                    0.1,  # Base confidence
                    0.1 if indicators.get('volume_ratio', 1.0) > 1.2 else 0  # Volume confirmation
                ])
                
                confidence = sum(confidence_factors)
                return (SignalType.SELL, confidence)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error identifying momentum signal: {str(e)}")
            return None
    
    def _has_recent_divergence(self, symbol: str, divergence_type: str) -> bool:
        """Check for recent momentum divergence"""
        try:
            if symbol not in self.divergence_history:
                return False
            
            recent_cutoff = datetime.utcnow() - timedelta(hours=4)
            recent_divergences = [
                d for d in self.divergence_history[symbol] 
                if d['timestamp'] > recent_cutoff and d['type'] == divergence_type
            ]
            
            return len(recent_divergences) > 0
            
        except Exception as e:
            self.logger.error(f"Error checking recent divergence: {str(e)}")
            return False
    
    def _validate_oscillator_agreement(self, signal: TradingSignalCreate) -> bool:
        """Validate oscillator agreement for signal"""
        try:
            if signal.signal_type == SignalType.BUY:
                return signal.indicators.get('extreme_oversold', False)
            else:  # SELL
                return signal.indicators.get('extreme_overbought', False)
            
        except Exception as e:
            self.logger.error(f"Error validating oscillator agreement: {str(e)}")
            return False
    
    def _validate_momentum_strength(self, signal: TradingSignalCreate) -> bool:
        """Validate momentum strength"""
        try:
            momentum_score = abs(signal.indicators.get('momentum_score', 0))
            return momentum_score >= 0.5
            
        except Exception as e:
            self.logger.error(f"Error validating momentum strength: {str(e)}")
            return False
    
    def _validate_signal_consistency(self, signal: TradingSignalCreate) -> bool:
        """Validate signal consistency with momentum state"""
        try:
            symbol = signal.symbol
            if symbol not in self.momentum_state:
                return True
            
            current_momentum = self.momentum_state[symbol]['current_momentum']
            
            # Check signal-momentum alignment
            if signal.signal_type == SignalType.BUY:
                return current_momentum in ['EXTREME_OVERSOLD', 'BULLISH']
            else:  # SELL
                return current_momentum in ['EXTREME_OVERBOUGHT', 'BEARISH']
            
        except Exception as e:
            self.logger.error(f"Error validating signal consistency: {str(e)}")
            return True
