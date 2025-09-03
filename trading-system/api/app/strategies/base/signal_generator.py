"""
Signal Generation Framework

This module provides the core signal generation functionality,
including signal validation, filtering, and optimization.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
import numpy as np
import pandas as pd

from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate
from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)


class SignalConfidence(Enum):
    """Signal confidence levels"""
    VERY_LOW = 0.2
    LOW = 0.4
    MEDIUM = 0.6
    HIGH = 0.8
    VERY_HIGH = 0.95


class MarketCondition(Enum):
    """Market condition types"""
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    SIDEWAYS = "sideways"
    VOLATILE = "volatile"
    LOW_VOLATILITY = "low_volatility"


class SignalGenerator:
    """
    Signal Generation Engine
    
    Provides advanced signal generation, validation, and filtering capabilities.
    """
    
    def __init__(self, strategy_id: str, strategy_type: str):
        self.strategy_id = strategy_id
        self.strategy_type = strategy_type
        self.logger = logging.getLogger(f"SignalGenerator.{strategy_type}")
        
        # Signal generation parameters
        self.min_confidence = 0.5
        self.max_signals_per_symbol = 3
        self.signal_cooldown_minutes = 15
        
        # Recent signals tracking
        self.recent_signals = {}
        
    def generate_buy_signal(
        self,
        symbol: str,
        current_price: float,
        indicators: Dict[str, float],
        timeframe: str,
        confidence: float,
        stop_loss_pct: Optional[float] = None,
        take_profit_pct: Optional[float] = None
    ) -> Optional[TradingSignalCreate]:
        """
        Generate a buy signal
        
        Args:
            symbol: Trading symbol
            current_price: Current market price
            indicators: Technical indicator values
            timeframe: Signal timeframe
            confidence: Signal confidence (0.0 to 1.0)
            stop_loss_pct: Stop loss percentage
            take_profit_pct: Take profit percentage
            
        Returns:
            Buy signal or None if conditions not met
        """
        try:
            # Validate confidence level
            if confidence < self.min_confidence:
                self.logger.debug(f"Buy signal confidence too low: {confidence}")
                return None
            
            # Check signal cooldown
            if not self._check_signal_cooldown(symbol, SignalType.BUY):
                return None
            
            # Calculate stop loss and take profit
            stop_loss_price = None
            take_profit_price = None
            
            if stop_loss_pct:
                stop_loss_price = current_price * (1 - stop_loss_pct / 100)
            
            if take_profit_pct:
                take_profit_price = current_price * (1 + take_profit_pct / 100)
            
            # Create signal
            signal = TradingSignalCreate(
                strategy_id=self.strategy_id,
                symbol=symbol,
                signal_type=SignalType.BUY,
                strength=self._determine_signal_strength(confidence),
                confidence=Decimal(str(confidence)),
                current_price=Decimal(str(current_price)),
                stop_loss_price=Decimal(str(stop_loss_price)) if stop_loss_price else None,
                take_profit_price=Decimal(str(take_profit_price)) if take_profit_price else None,
                timeframe=timeframe,
                indicators=indicators,
                market_conditions=self._analyze_market_conditions(indicators)
            )
            
            # Track signal
            self._track_signal(symbol, SignalType.BUY)
            
            self.logger.info(f"Generated BUY signal: {symbol} @ {current_price} (confidence: {confidence:.2f})")
            return signal
            
        except Exception as e:
            self.logger.error(f"Error generating buy signal: {str(e)}")
            return None
    
    def generate_sell_signal(
        self,
        symbol: str,
        current_price: float,
        indicators: Dict[str, float],
        timeframe: str,
        confidence: float,
        stop_loss_pct: Optional[float] = None,
        take_profit_pct: Optional[float] = None
    ) -> Optional[TradingSignalCreate]:
        """
        Generate a sell signal
        
        Args:
            symbol: Trading symbol
            current_price: Current market price
            indicators: Technical indicator values
            timeframe: Signal timeframe
            confidence: Signal confidence (0.0 to 1.0)
            stop_loss_pct: Stop loss percentage
            take_profit_pct: Take profit percentage
            
        Returns:
            Sell signal or None if conditions not met
        """
        try:
            # Validate confidence level
            if confidence < self.min_confidence:
                self.logger.debug(f"Sell signal confidence too low: {confidence}")
                return None
            
            # Check signal cooldown
            if not self._check_signal_cooldown(symbol, SignalType.SELL):
                return None
            
            # Calculate stop loss and take profit
            stop_loss_price = None
            take_profit_price = None
            
            if stop_loss_pct:
                stop_loss_price = current_price * (1 + stop_loss_pct / 100)
            
            if take_profit_pct:
                take_profit_price = current_price * (1 - take_profit_pct / 100)
            
            # Create signal
            signal = TradingSignalCreate(
                strategy_id=self.strategy_id,
                symbol=symbol,
                signal_type=SignalType.SELL,
                strength=self._determine_signal_strength(confidence),
                confidence=Decimal(str(confidence)),
                current_price=Decimal(str(current_price)),
                stop_loss_price=Decimal(str(stop_loss_price)) if stop_loss_price else None,
                take_profit_price=Decimal(str(take_profit_price)) if take_profit_price else None,
                timeframe=timeframe,
                indicators=indicators,
                market_conditions=self._analyze_market_conditions(indicators)
            )
            
            # Track signal
            self._track_signal(symbol, SignalType.SELL)
            
            self.logger.info(f"Generated SELL signal: {symbol} @ {current_price} (confidence: {confidence:.2f})")
            return signal
            
        except Exception as e:
            self.logger.error(f"Error generating sell signal: {str(e)}")
            return None
    
    def validate_signal_conditions(
        self,
        symbol: str,
        signal_type: SignalType,
        indicators: Dict[str, float],
        market_conditions: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Validate signal generation conditions
        
        Args:
            symbol: Trading symbol
            signal_type: Type of signal
            indicators: Technical indicator values
            market_conditions: Current market conditions
            
        Returns:
            Tuple of (is_valid, reason)
        """
        try:
            # Check for required indicators
            required_indicators = ['current_price', 'rsi', 'macd']
            for indicator in required_indicators:
                if indicator not in indicators or indicators[indicator] is None:
                    return False, f"Missing required indicator: {indicator}"
            
            # Check RSI conditions
            rsi = indicators.get('rsi', 50)
            if signal_type == SignalType.BUY and rsi > 70:
                return False, "RSI overbought condition"
            elif signal_type == SignalType.SELL and rsi < 30:
                return False, "RSI oversold condition"
            
            # Check MACD conditions
            macd = indicators.get('macd', 0)
            macd_signal = indicators.get('macd_signal', 0)
            
            if signal_type == SignalType.BUY and macd < macd_signal:
                return False, "MACD bearish condition"
            elif signal_type == SignalType.SELL and macd > macd_signal:
                return False, "MACD bullish condition"
            
            # Check volatility conditions
            atr = indicators.get('atr', 0)
            current_price = indicators.get('current_price', 0)
            
            if current_price > 0:
                volatility_pct = (atr / current_price) * 100
                if volatility_pct > 5.0:  # High volatility threshold
                    return False, f"High volatility condition: {volatility_pct:.2f}%"
            
            return True, "Signal conditions validated"
            
        except Exception as e:
            self.logger.error(f"Error validating signal conditions: {str(e)}")
            return False, f"Validation error: {str(e)}"
    
    def calculate_signal_confidence(
        self,
        indicators: Dict[str, float],
        signal_type: SignalType,
        strategy_specific_factors: Optional[Dict[str, float]] = None
    ) -> float:
        """
        Calculate signal confidence based on multiple factors
        
        Args:
            indicators: Technical indicator values
            signal_type: Type of signal
            strategy_specific_factors: Additional strategy-specific factors
            
        Returns:
            Confidence score (0.0 to 1.0)
        """
        try:
            confidence_factors = []
            
            # RSI factor
            rsi = indicators.get('rsi', 50)
            if signal_type == SignalType.BUY:
                rsi_factor = max(0, (50 - rsi) / 20) if rsi < 50 else 0
            else:  # SELL
                rsi_factor = max(0, (rsi - 50) / 20) if rsi > 50 else 0
            confidence_factors.append(rsi_factor)
            
            # MACD factor
            macd = indicators.get('macd', 0)
            macd_signal = indicators.get('macd_signal', 0)
            macd_histogram = indicators.get('macd_histogram', 0)
            
            if signal_type == SignalType.BUY:
                macd_factor = 1.0 if macd > macd_signal and macd_histogram > 0 else 0.3
            else:  # SELL
                macd_factor = 1.0 if macd < macd_signal and macd_histogram < 0 else 0.3
            confidence_factors.append(macd_factor)
            
            # Moving average factor
            current_price = indicators.get('current_price', 0)
            sma_20 = indicators.get('sma_20', 0)
            ema_12 = indicators.get('ema_12', 0)
            
            if current_price > 0 and sma_20 > 0 and ema_12 > 0:
                if signal_type == SignalType.BUY:
                    ma_factor = 1.0 if current_price > sma_20 and ema_12 > sma_20 else 0.5
                else:  # SELL
                    ma_factor = 1.0 if current_price < sma_20 and ema_12 < sma_20 else 0.5
                confidence_factors.append(ma_factor)
            
            # Bollinger Bands factor
            bb_upper = indicators.get('bb_upper', 0)
            bb_lower = indicators.get('bb_lower', 0)
            bb_middle = indicators.get('bb_middle', 0)
            
            if current_price > 0 and bb_upper > 0 and bb_lower > 0:
                if signal_type == SignalType.BUY:
                    bb_factor = 1.0 if current_price < bb_middle else 0.3
                else:  # SELL
                    bb_factor = 1.0 if current_price > bb_middle else 0.3
                confidence_factors.append(bb_factor)
            
            # Volume factor (if available)
            current_volume = indicators.get('current_volume', 0)
            if current_volume > 0:
                # Simplified volume analysis - higher volume increases confidence
                volume_factor = min(1.0, current_volume / 1000000)  # Normalize volume
                confidence_factors.append(volume_factor)
            
            # Strategy-specific factors
            if strategy_specific_factors:
                for factor_name, factor_value in strategy_specific_factors.items():
                    if isinstance(factor_value, (int, float)) and 0 <= factor_value <= 1:
                        confidence_factors.append(factor_value)
            
            # Calculate weighted average confidence
            if confidence_factors:
                confidence = sum(confidence_factors) / len(confidence_factors)
                return min(1.0, max(0.0, confidence))
            else:
                return 0.5  # Default confidence
                
        except Exception as e:
            self.logger.error(f"Error calculating signal confidence: {str(e)}")
            return 0.5
    
    def filter_signals(self, signals: List[TradingSignalCreate]) -> List[TradingSignalCreate]:
        """
        Filter and prioritize signals based on various criteria
        
        Args:
            signals: List of generated signals
            
        Returns:
            Filtered and prioritized signals
        """
        try:
            if not signals:
                return []
            
            # Remove duplicate signals for the same symbol
            unique_signals = {}
            for signal in signals:
                key = f"{signal.symbol}_{signal.signal_type}"
                if key not in unique_signals or signal.confidence > unique_signals[key].confidence:
                    unique_signals[key] = signal
            
            filtered_signals = list(unique_signals.values())
            
            # Sort by confidence (highest first)
            filtered_signals.sort(key=lambda x: x.confidence, reverse=True)
            
            # Limit number of signals per symbol
            symbol_counts = {}
            final_signals = []
            
            for signal in filtered_signals:
                symbol_count = symbol_counts.get(signal.symbol, 0)
                if symbol_count < self.max_signals_per_symbol:
                    final_signals.append(signal)
                    symbol_counts[signal.symbol] = symbol_count + 1
            
            self.logger.info(f"Filtered {len(signals)} signals to {len(final_signals)} final signals")
            return final_signals
            
        except Exception as e:
            self.logger.error(f"Error filtering signals: {str(e)}")
            return signals
    
    # Private helper methods
    def _check_signal_cooldown(self, symbol: str, signal_type: SignalType) -> bool:
        """Check if signal cooldown period has passed"""
        try:
            key = f"{symbol}_{signal_type}"
            if key in self.recent_signals:
                last_signal_time = self.recent_signals[key]
                cooldown_period = timedelta(minutes=self.signal_cooldown_minutes)
                if datetime.utcnow() - last_signal_time < cooldown_period:
                    return False
            return True
        except Exception:
            return True
    
    def _track_signal(self, symbol: str, signal_type: SignalType) -> None:
        """Track signal generation time for cooldown purposes"""
        try:
            key = f"{symbol}_{signal_type}"
            self.recent_signals[key] = datetime.utcnow()
        except Exception:
            pass
    
    def _determine_signal_strength(self, confidence: float) -> SignalStrength:
        """Determine signal strength based on confidence level"""
        if confidence >= 0.8:
            return SignalStrength.VERY_STRONG
        elif confidence >= 0.65:
            return SignalStrength.STRONG
        elif confidence >= 0.5:
            return SignalStrength.MODERATE
        else:
            return SignalStrength.WEAK
    
    def _analyze_market_conditions(self, indicators: Dict[str, float]) -> Dict[str, Any]:
        """Analyze current market conditions"""
        try:
            conditions = {
                "timestamp": datetime.utcnow().isoformat(),
                "strategy_type": self.strategy_type
            }
            
            # Trend analysis
            current_price = indicators.get('current_price', 0)
            sma_20 = indicators.get('sma_20', 0)
            sma_50 = indicators.get('sma_50', 0)
            
            if current_price > 0 and sma_20 > 0:
                if sma_50 and sma_20 > sma_50 and current_price > sma_20:
                    conditions['trend'] = MarketCondition.TRENDING_UP.value
                elif sma_50 and sma_20 < sma_50 and current_price < sma_20:
                    conditions['trend'] = MarketCondition.TRENDING_DOWN.value
                else:
                    conditions['trend'] = MarketCondition.SIDEWAYS.value
            
            # Volatility analysis
            atr = indicators.get('atr', 0)
            if current_price > 0 and atr > 0:
                volatility_pct = (atr / current_price) * 100
                if volatility_pct > 3.0:
                    conditions['volatility'] = MarketCondition.VOLATILE.value
                else:
                    conditions['volatility'] = MarketCondition.LOW_VOLATILITY.value
                conditions['volatility_pct'] = volatility_pct
            
            # RSI condition
            rsi = indicators.get('rsi', 50)
            if rsi > 70:
                conditions['rsi_condition'] = 'overbought'
            elif rsi < 30:
                conditions['rsi_condition'] = 'oversold'
            else:
                conditions['rsi_condition'] = 'neutral'
            
            return conditions
            
        except Exception as e:
            self.logger.error(f"Error analyzing market conditions: {str(e)}")
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "strategy_type": self.strategy_type,
                "error": str(e)
            }
