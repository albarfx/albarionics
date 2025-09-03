"""
Bollinger Bands Mean Reversion Strategy

This module implements a mean reversion strategy based on Bollinger Bands,
trading when price deviates significantly from the moving average.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any
import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.strategies.base.strategy_base import BaseStrategy
from app.strategies.base.signal_generator import SignalGenerator
from app.models.strategy import Strategy, SignalType
from app.schemas.strategy import TradingSignalCreate
from app.core.exceptions import StrategyException

logger = logging.getLogger(__name__)


class BollingerBandsMeanReversionStrategy(BaseStrategy):
    """
    Bollinger Bands Mean Reversion Strategy
    
    This strategy identifies mean reversion opportunities when price
    touches or exceeds the Bollinger Bands boundaries.
    """
    
    def __init__(self, strategy_config: Strategy, db_session: AsyncSession):
        super().__init__(strategy_config, db_session)
        
        # Bollinger Bands parameters
        self.bb_period = self.parameters.get('bb_period', 20)
        self.bb_std_dev = self.parameters.get('bb_std_dev', 2.0)
        self.bb_squeeze_threshold = self.parameters.get('bb_squeeze_threshold', 0.02)  # 2%
        
        # Mean reversion parameters
        self.oversold_threshold = self.parameters.get('oversold_threshold', 0.2)  # 20% below middle
        self.overbought_threshold = self.parameters.get('overbought_threshold', 0.2)  # 20% above middle
        self.min_reversion_confidence = self.parameters.get('min_reversion_confidence', 0.6)
        self.max_holding_period_hours = self.parameters.get('max_holding_period_hours', 24)
        
        # Risk management
        self.stop_loss_atr_multiplier = self.parameters.get('stop_loss_atr_multiplier', 2.0)
        self.take_profit_atr_multiplier = self.parameters.get('take_profit_atr_multiplier', 1.5)
        
        # Additional filters
        self.use_rsi_filter = self.parameters.get('use_rsi_filter', True)
        self.rsi_oversold = self.parameters.get('rsi_oversold', 30)
        self.rsi_overbought = self.parameters.get('rsi_overbought', 70)
        self.use_volume_filter = self.parameters.get('use_volume_filter', True)
        self.min_volume_ratio = self.parameters.get('min_volume_ratio', 1.2)  # 20% above average
        
        # Initialize signal generator
        self.signal_generator = SignalGenerator(str(self.config.id), "mean_reversion")
        
        # Strategy state
        self.recent_signals = {}
        self.position_entry_times = {}
        
    async def initialize(self) -> bool:
        """Initialize the Bollinger Bands mean reversion strategy"""
        try:
            self.logger.info(f"Initializing Bollinger Bands mean reversion strategy: {self.name}")
            
            # Validate parameters
            if self.bb_period < 10:
                raise StrategyException("Bollinger Bands period must be at least 10")
            
            if self.bb_std_dev <= 0:
                raise StrategyException("Bollinger Bands standard deviation must be positive")
            
            if not (0 < self.oversold_threshold < 1):
                raise StrategyException("Oversold threshold must be between 0 and 1")
            
            if not (0 < self.overbought_threshold < 1):
                raise StrategyException("Overbought threshold must be between 0 and 1")
            
            # Initialize tracking for all symbols
            for symbol in self.symbols:
                self.recent_signals[symbol] = []
                self.position_entry_times[symbol] = {}
            
            self.logger.info("Bollinger Bands mean reversion strategy initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Bollinger Bands strategy: {str(e)}")
            return False
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate mean reversion signals based on Bollinger Bands"""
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
                    
                    # Get current indicators
                    indicators = self.state.indicators.get(key, {})
                    if not indicators:
                        continue
                    
                    # Check for mean reversion opportunities
                    signal = await self._analyze_mean_reversion_opportunity(
                        symbol, indicators, timeframe, data
                    )
                    
                    if signal:
                        signals.append(signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating Bollinger Bands signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update technical indicators for Bollinger Bands strategy"""
        try:
            # Calculate base technical indicators
            indicators = self._calculate_technical_indicators(data)
            
            # Calculate Bollinger Bands specific indicators
            bb_indicators = await self._calculate_bollinger_bands_indicators(data)
            indicators.update(bb_indicators)
            
            # Calculate mean reversion specific indicators
            mr_indicators = await self._calculate_mean_reversion_indicators(symbol, data, indicators)
            indicators.update(mr_indicators)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating indicators for {symbol}_{timeframe}: {str(e)}")
            return {}
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate mean reversion signal"""
        try:
            # Check position limits
            if not await self._check_position_limits(signal.symbol):
                return False
            
            # Check signal cooldown
            if not await self._check_signal_cooldown(signal.symbol, signal.signal_type):
                return False
            
            # Validate Bollinger Bands conditions
            if not await self._validate_bollinger_conditions(signal):
                return False
            
            # Check additional filters
            if not await self._validate_additional_filters(signal):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating signal: {str(e)}")
            return False
    
    async def _analyze_mean_reversion_opportunity(
        self, 
        symbol: str, 
        indicators: Dict[str, float], 
        timeframe: str,
        data: pd.DataFrame
    ) -> Optional[TradingSignalCreate]:
        """Analyze for mean reversion opportunities"""
        try:
            current_price = indicators.get('current_price', 0)
            bb_upper = indicators.get('bb_upper', 0)
            bb_lower = indicators.get('bb_lower', 0)
            bb_middle = indicators.get('bb_middle', 0)
            
            if not all([current_price, bb_upper, bb_lower, bb_middle]):
                return None
            
            # Check for Bollinger Bands squeeze (low volatility)
            bb_width = (bb_upper - bb_lower) / bb_middle
            if bb_width < self.bb_squeeze_threshold:
                self.logger.debug(f"Bollinger Bands squeeze detected for {symbol}, skipping")
                return None
            
            # Calculate position relative to bands
            bb_position = (current_price - bb_middle) / (bb_upper - bb_middle)
            
            signal_type = None
            confidence = 0.0
            
            # Check for oversold condition (price near lower band)
            if current_price <= bb_lower * (1 + self.oversold_threshold):
                # Potential buy signal (mean reversion up)
                signal_type = SignalType.BUY
                confidence = await self._calculate_mean_reversion_confidence(
                    symbol, SignalType.BUY, indicators, bb_position
                )
                
            # Check for overbought condition (price near upper band)
            elif current_price >= bb_upper * (1 - self.overbought_threshold):
                # Potential sell signal (mean reversion down)
                signal_type = SignalType.SELL
                confidence = await self._calculate_mean_reversion_confidence(
                    symbol, SignalType.SELL, indicators, bb_position
                )
            
            if signal_type and confidence >= self.min_reversion_confidence:
                # Calculate stop loss and take profit
                atr = indicators.get('atr', 0)
                stop_loss_price, take_profit_price = await self._calculate_stop_take_profit(
                    current_price, signal_type, atr
                )
                
                # Create signal
                signal = TradingSignalCreate(
                    strategy_id=self.config.id,
                    symbol=symbol,
                    signal_type=signal_type,
                    strength=self.signal_generator._determine_signal_strength(confidence),
                    confidence=Decimal(str(confidence)),
                    current_price=Decimal(str(current_price)),
                    stop_loss_price=Decimal(str(stop_loss_price)) if stop_loss_price else None,
                    take_profit_price=Decimal(str(take_profit_price)) if take_profit_price else None,
                    timeframe=timeframe,
                    indicators=indicators,
                    market_conditions={
                        "timestamp": datetime.utcnow().isoformat(),
                        "strategy_type": "mean_reversion",
                        "bb_position": bb_position,
                        "bb_width": bb_width,
                        "reversion_type": "bollinger_bands"
                    }
                )
                
                # Track signal
                self._track_signal(symbol, signal_type)
                
                self.logger.info(
                    f"Generated {signal_type} mean reversion signal for {symbol} "
                    f"@ {current_price} (confidence: {confidence:.2f})"
                )
                
                return signal
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error analyzing mean reversion opportunity: {str(e)}")
            return None
    
    async def _calculate_bollinger_bands_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate Bollinger Bands specific indicators"""
        try:
            indicators = {}
            
            if len(data) < self.bb_period:
                return indicators
            
            # Calculate Bollinger Bands
            sma = data['close'].rolling(self.bb_period).mean()
            std = data['close'].rolling(self.bb_period).std()
            
            bb_upper = sma + (std * self.bb_std_dev)
            bb_lower = sma - (std * self.bb_std_dev)
            bb_middle = sma
            
            # Current values
            indicators['bb_upper'] = bb_upper.iloc[-1]
            indicators['bb_lower'] = bb_lower.iloc[-1]
            indicators['bb_middle'] = bb_middle.iloc[-1]
            
            # Bollinger Bands width (volatility measure)
            bb_width = (bb_upper - bb_lower) / bb_middle
            indicators['bb_width'] = bb_width.iloc[-1]
            
            # %B indicator (position within bands)
            current_price = data['close'].iloc[-1]
            percent_b = (current_price - bb_lower.iloc[-1]) / (bb_upper.iloc[-1] - bb_lower.iloc[-1])
            indicators['percent_b'] = percent_b
            
            # Bollinger Bands squeeze detection
            bb_squeeze = bb_width < bb_width.rolling(20).mean() * 0.8
            indicators['bb_squeeze'] = float(bb_squeeze.iloc[-1])
            
            # Distance from middle band
            distance_from_middle = abs(current_price - bb_middle.iloc[-1]) / bb_middle.iloc[-1]
            indicators['bb_distance_from_middle'] = distance_from_middle
            
            # Band penetration (how far outside bands)
            if current_price > bb_upper.iloc[-1]:
                band_penetration = (current_price - bb_upper.iloc[-1]) / bb_upper.iloc[-1]
            elif current_price < bb_lower.iloc[-1]:
                band_penetration = (bb_lower.iloc[-1] - current_price) / bb_lower.iloc[-1]
            else:
                band_penetration = 0
            indicators['bb_band_penetration'] = band_penetration
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error calculating Bollinger Bands indicators: {str(e)}")
            return {}
    
    async def _calculate_mean_reversion_indicators(
        self, 
        symbol: str, 
        data: pd.DataFrame, 
        base_indicators: Dict[str, float]
    ) -> Dict[str, float]:
        """Calculate mean reversion specific indicators"""
        try:
            mr_indicators = {}
            
            # Price deviation from various moving averages
            current_price = data['close'].iloc[-1]
            
            # Deviation from SMA
            sma_20 = base_indicators.get('sma_20', current_price)
            if sma_20 > 0:
                sma_deviation = (current_price - sma_20) / sma_20
                mr_indicators['sma_deviation'] = sma_deviation
            
            # Z-Score (standardized price deviation)
            if len(data) >= 20:
                price_mean = data['close'].rolling(20).mean().iloc[-1]
                price_std = data['close'].rolling(20).std().iloc[-1]
                if price_std > 0:
                    z_score = (current_price - price_mean) / price_std
                    mr_indicators['z_score'] = z_score
            
            # Mean reversion momentum
            if len(data) >= 5:
                price_change_5 = data['close'].pct_change(5).iloc[-1]
                mr_indicators['momentum_5'] = price_change_5
            
            # Volume analysis for mean reversion
            if 'volume' in data.columns and len(data) >= 20:
                current_volume = data['volume'].iloc[-1]
                avg_volume = data['volume'].rolling(20).mean().iloc[-1]
                if avg_volume > 0:
                    volume_ratio = current_volume / avg_volume
                    mr_indicators['volume_ratio'] = volume_ratio
            
            # Volatility regime
            if len(data) >= 20:
                returns = data['close'].pct_change()
                current_volatility = returns.rolling(5).std().iloc[-1]
                avg_volatility = returns.rolling(20).std().iloc[-1]
                if avg_volatility > 0:
                    volatility_regime = current_volatility / avg_volatility
                    mr_indicators['volatility_regime'] = volatility_regime
            
            return mr_indicators
            
        except Exception as e:
            self.logger.error(f"Error calculating mean reversion indicators: {str(e)}")
            return {}
    
    async def _calculate_mean_reversion_confidence(
        self, 
        symbol: str, 
        signal_type: SignalType, 
        indicators: Dict[str, float],
        bb_position: float
    ) -> float:
        """Calculate confidence for mean reversion signal"""
        try:
            confidence_factors = []
            
            # Bollinger Bands position factor
            bb_position_factor = min(1.0, abs(bb_position))  # Further from middle = higher confidence
            confidence_factors.append(bb_position_factor)
            
            # RSI confirmation
            if self.use_rsi_filter:
                rsi = indicators.get('rsi', 50)
                if signal_type == SignalType.BUY and rsi < self.rsi_oversold:
                    rsi_factor = 0.9
                elif signal_type == SignalType.SELL and rsi > self.rsi_overbought:
                    rsi_factor = 0.9
                elif signal_type == SignalType.BUY and rsi < 50:
                    rsi_factor = 0.7
                elif signal_type == SignalType.SELL and rsi > 50:
                    rsi_factor = 0.7
                else:
                    rsi_factor = 0.3
                confidence_factors.append(rsi_factor)
            
            # Volume confirmation
            if self.use_volume_filter:
                volume_ratio = indicators.get('volume_ratio', 1.0)
                if volume_ratio >= self.min_volume_ratio:
                    volume_factor = 0.8
                elif volume_ratio >= 1.0:
                    volume_factor = 0.6
                else:
                    volume_factor = 0.4
                confidence_factors.append(volume_factor)
            
            # Z-Score factor
            z_score = indicators.get('z_score', 0)
            if abs(z_score) > 2.0:  # Strong deviation
                z_score_factor = 0.9
            elif abs(z_score) > 1.5:  # Moderate deviation
                z_score_factor = 0.7
            else:
                z_score_factor = 0.5
            confidence_factors.append(z_score_factor)
            
            # Volatility regime factor
            volatility_regime = indicators.get('volatility_regime', 1.0)
            if volatility_regime < 0.8:  # Low volatility regime
                volatility_factor = 0.8
            elif volatility_regime < 1.2:  # Normal volatility
                volatility_factor = 0.6
            else:  # High volatility
                volatility_factor = 0.4
            confidence_factors.append(volatility_factor)
            
            # MACD divergence factor
            macd = indicators.get('macd', 0)
            macd_signal = indicators.get('macd_signal', 0)
            
            if signal_type == SignalType.BUY and macd > macd_signal:
                macd_factor = 0.7
            elif signal_type == SignalType.SELL and macd < macd_signal:
                macd_factor = 0.7
            else:
                macd_factor = 0.5
            confidence_factors.append(macd_factor)
            
            # Calculate final confidence
            final_confidence = sum(confidence_factors) / len(confidence_factors)
            return min(1.0, max(0.0, final_confidence))
            
        except Exception as e:
            self.logger.error(f"Error calculating mean reversion confidence: {str(e)}")
            return 0.5
    
    async def _calculate_stop_take_profit(
        self, 
        current_price: float, 
        signal_type: SignalType, 
        atr: float
    ) -> tuple[Optional[float], Optional[float]]:
        """Calculate stop loss and take profit levels"""
        try:
            if atr <= 0:
                return None, None
            
            stop_loss_distance = atr * self.stop_loss_atr_multiplier
            take_profit_distance = atr * self.take_profit_atr_multiplier
            
            if signal_type == SignalType.BUY:
                stop_loss_price = current_price - stop_loss_distance
                take_profit_price = current_price + take_profit_distance
            else:  # SELL
                stop_loss_price = current_price + stop_loss_distance
                take_profit_price = current_price - take_profit_distance
            
            return stop_loss_price, take_profit_price
            
        except Exception as e:
            self.logger.error(f"Error calculating stop/take profit: {str(e)}")
            return None, None
    
    async def _check_position_limits(self, symbol: str) -> bool:
        """Check if we can open new positions"""
        try:
            # Check maximum positions limit
            current_positions = len(self.state.positions)
            if current_positions >= self.max_positions:
                return False
            
            # Check if we already have a position in this symbol
            if symbol in self.state.positions:
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking position limits: {str(e)}")
            return False
    
    async def _check_signal_cooldown(self, symbol: str, signal_type: SignalType) -> bool:
        """Check signal cooldown period"""
        try:
            recent_signals = self.recent_signals.get(symbol, [])
            if not recent_signals:
                return True
            
            # Check for recent signals of the same type
            cooldown_period = timedelta(hours=1)  # 1 hour cooldown
            current_time = datetime.utcnow()
            
            for signal_info in recent_signals:
                if (signal_info['type'] == signal_type and 
                    current_time - signal_info['timestamp'] < cooldown_period):
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking signal cooldown: {str(e)}")
            return True
    
    async def _validate_bollinger_conditions(self, signal: TradingSignalCreate) -> bool:
        """Validate Bollinger Bands specific conditions"""
        try:
            indicators = signal.indicators or {}
            
            # Check for Bollinger Bands squeeze
            bb_squeeze = indicators.get('bb_squeeze', 0)
            if bb_squeeze:
                return False  # Avoid trading during low volatility
            
            # Check band penetration
            band_penetration = indicators.get('bb_band_penetration', 0)
            if band_penetration > 0.05:  # More than 5% outside bands
                return False  # Too extreme
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating Bollinger conditions: {str(e)}")
            return False
    
    async def _validate_additional_filters(self, signal: TradingSignalCreate) -> bool:
        """Validate additional filters"""
        try:
            indicators = signal.indicators or {}
            
            # RSI filter
            if self.use_rsi_filter:
                rsi = indicators.get('rsi', 50)
                if signal.signal_type == SignalType.BUY and rsi > 60:
                    return False
                elif signal.signal_type == SignalType.SELL and rsi < 40:
                    return False
            
            # Volume filter
            if self.use_volume_filter:
                volume_ratio = indicators.get('volume_ratio', 0)
                if volume_ratio < 0.8:  # Below average volume
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating additional filters: {str(e)}")
            return False
    
    def _track_signal(self, symbol: str, signal_type: SignalType) -> None:
        """Track signal for cooldown purposes"""
        try:
            if symbol not in self.recent_signals:
                self.recent_signals[symbol] = []
            
            signal_info = {
                'type': signal_type,
                'timestamp': datetime.utcnow()
            }
            
            self.recent_signals[symbol].append(signal_info)
            
            # Keep only recent signals (last 10)
            if len(self.recent_signals[symbol]) > 10:
                self.recent_signals[symbol] = self.recent_signals[symbol][-10:]
                
        except Exception as e:
            self.logger.error(f"Error tracking signal: {str(e)}")
    
    async def get_strategy_metrics(self) -> Dict[str, Any]:
        """Get Bollinger Bands strategy specific metrics"""
        try:
            base_metrics = await self.get_strategy_status()
            
            # Add strategy specific metrics
            bb_metrics = {
                'recent_signals_count': sum(len(signals) for signals in self.recent_signals.values()),
                'active_positions_by_symbol': {
                    symbol: len(positions) for symbol, positions in self.state.positions.items()
                },
                'avg_holding_period_hours': await self._calculate_avg_holding_period(),
                'mean_reversion_success_rate': await self._calculate_success_rate()
            }
            
            base_metrics.update(bb_metrics)
            return base_metrics
            
        except Exception as e:
            self.logger.error(f"Error getting strategy metrics: {str(e)}")
            return await self.get_strategy_status()
    
    async def _calculate_avg_holding_period(self) -> float:
        """Calculate average holding period for positions"""
        try:
            holding_periods = []
            current_time = datetime.utcnow()
            
            for symbol, entry_times in self.position_entry_times.items():
                for position_id, entry_time in entry_times.items():
                    holding_period = (current_time - entry_time).total_seconds() / 3600  # Hours
                    holding_periods.append(holding_period)
            
            if holding_periods:
                return sum(holding_periods) / len(holding_periods)
            return 0.0
            
        except Exception as e:
            self.logger.error(f"Error calculating average holding period: {str(e)}")
            return 0.0
    
    async def _calculate_success_rate(self) -> float:
        """Calculate mean reversion success rate"""
        try:
            # This would require tracking completed trades
            # For now, return a placeholder
            return 0.0
            
        except Exception as e:
            self.logger.error(f"Error calculating success rate: {str(e)}")
            return 0.0
