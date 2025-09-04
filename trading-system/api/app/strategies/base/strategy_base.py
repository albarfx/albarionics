"""
Base Strategy Framework

This module provides the abstract base class for all trading strategies,
defining the common interface and core functionality.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
from uuid import UUID
import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.strategy import Strategy, TradingSignal, SignalType, SignalStrength
from app.models.market_data import TickData, OHLCVData
from app.models.trading import Trade
from app.schemas.strategy import TradingSignalCreate
from app.core.exceptions import StrategyException, ValidationException

logger = logging.getLogger(__name__)


class StrategyState:
    """Strategy execution state management"""
    
    def __init__(self):
        self.is_running = False
        self.last_update = None
        self.positions = {}
        self.indicators = {}
        self.market_data = {}
        self.performance_metrics = {}
        
    def reset(self):
        """Reset strategy state"""
        self.is_running = False
        self.last_update = None
        self.positions.clear()
        self.indicators.clear()
        self.market_data.clear()
        self.performance_metrics.clear()


class BaseStrategy(ABC):
    """
    Abstract Base Strategy Class
    
    All trading strategies must inherit from this class and implement
    the required abstract methods.
    """
    
    def __init__(self, strategy_config: Strategy, db_session: AsyncSession):
        self.config = strategy_config
        self.db = db_session
        self.state = StrategyState()
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        
        # Strategy metadata
        self.name = strategy_config.name
        self.strategy_type = strategy_config.strategy_type
        self.symbols = strategy_config.symbols
        self.timeframes = strategy_config.timeframes
        self.parameters = strategy_config.parameters
        
        # Risk management
        self.max_positions = strategy_config.max_positions
        self.position_size_method = strategy_config.position_size_method
        self.position_size_value = strategy_config.position_size_value
        self.stop_loss_pct = strategy_config.stop_loss_pct
        self.take_profit_pct = strategy_config.take_profit_pct
        
        # Performance tracking
        self.signals_generated = 0
        self.trades_executed = 0
        self.total_pnl = Decimal("0")
        
    async def initialize(self) -> bool:
        """
        Initialize the strategy
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            self.logger.info(f"Initializing base strategy: {self.name}")
            # Base strategy initialization - can be overridden by subclasses
            return True
        except Exception as e:
            self.logger.error(f"Error initializing base strategy: {str(e)}")
            return False
    
    @abstractmethod
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """
        Generate trading signals based on market data
        
        Args:
            market_data: Dictionary containing market data for all symbols/timeframes
            
        Returns:
            List of trading signals to be executed
        """
        pass
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """
        Update technical indicators for a symbol/timeframe
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe (e.g., '1H', '4H', '1D')
            data: OHLCV data as pandas DataFrame
            
        Returns:
            Dictionary of calculated indicator values
        """
        try:
            # Calculate common technical indicators
            indicators = self._calculate_technical_indicators(data)
            return indicators
        except Exception as e:
            self.logger.error(f"Error updating indicators for {symbol}_{timeframe}: {str(e)}")
            return {}
    
    @abstractmethod
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """
        Validate a trading signal before execution
        
        Args:
            signal: Trading signal to validate
            
        Returns:
            True if signal is valid, False otherwise
        """
        pass
    
    async def start(self) -> bool:
        """
        Start the strategy execution
        
        Returns:
            True if started successfully, False otherwise
        """
        try:
            if self.state.is_running:
                self.logger.warning(f"Strategy {self.name} is already running")
                return True
            
            # Initialize strategy
            if not await self.initialize():
                self.logger.error(f"Failed to initialize strategy {self.name}")
                return False
            
            self.state.is_running = True
            self.state.last_update = datetime.utcnow()
            
            self.logger.info(f"Started strategy: {self.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error starting strategy {self.name}: {str(e)}")
            return False
    
    async def stop(self) -> bool:
        """
        Stop the strategy execution
        
        Returns:
            True if stopped successfully, False otherwise
        """
        try:
            if not self.state.is_running:
                self.logger.warning(f"Strategy {self.name} is not running")
                return True
            
            self.state.is_running = False
            self.logger.info(f"Stopped strategy: {self.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error stopping strategy {self.name}: {str(e)}")
            return False
    
    async def process_market_data(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """
        Process incoming market data and generate signals
        
        Args:
            market_data: Market data dictionary
            
        Returns:
            List of generated trading signals
        """
        try:
            if not self.state.is_running:
                return []
            
            # Update indicators for all symbols/timeframes
            await self._update_all_indicators(market_data)
            
            # Generate signals
            signals = await self.generate_signals(market_data)
            
            # Validate and filter signals
            validated_signals = []
            for signal in signals:
                if await self.validate_signal(signal):
                    validated_signals.append(signal)
                    self.signals_generated += 1
                else:
                    self.logger.debug(f"Signal validation failed: {signal.symbol} {signal.signal_type}")
            
            self.state.last_update = datetime.utcnow()
            return validated_signals
            
        except Exception as e:
            self.logger.error(f"Error processing market data: {str(e)}")
            return []
    
    async def calculate_position_size(self, symbol: str, signal: TradingSignalCreate) -> Decimal:
        """
        Calculate position size based on risk management rules
        
        Args:
            symbol: Trading symbol
            signal: Trading signal
            
        Returns:
            Position size in lots
        """
        try:
            if self.position_size_method == "fixed_percent":
                # Calculate position size based on account percentage
                account_balance = await self._get_account_balance()
                risk_amount = account_balance * self.position_size_value
                
                # Calculate position size based on stop loss distance
                if signal.stop_loss_price and signal.current_price:
                    stop_distance = abs(signal.current_price - signal.stop_loss_price)
                    if stop_distance > 0:
                        position_size = risk_amount / stop_distance
                        return min(position_size, Decimal("10.0"))  # Max 10 lots
                
                return self.position_size_value
            
            elif self.position_size_method == "fixed_lots":
                return self.position_size_value
            
            else:
                return Decimal("0.01")  # Default minimum
                
        except Exception as e:
            self.logger.error(f"Error calculating position size: {str(e)}")
            return Decimal("0.01")
    
    async def get_strategy_status(self) -> Dict[str, Any]:
        """
        Get current strategy status and metrics
        
        Returns:
            Dictionary containing strategy status information
        """
        return {
            "name": self.name,
            "type": self.strategy_type,
            "is_running": self.state.is_running,
            "last_update": self.state.last_update,
            "signals_generated": self.signals_generated,
            "trades_executed": self.trades_executed,
            "total_pnl": float(self.total_pnl),
            "symbols": self.symbols,
            "timeframes": self.timeframes,
            "positions_count": len(self.state.positions),
            "indicators_count": len(self.state.indicators)
        }
    
    # Protected helper methods
    async def _update_all_indicators(self, market_data: Dict[str, Any]) -> None:
        """Update indicators for all symbols and timeframes"""
        try:
            for symbol in self.symbols:
                for timeframe in self.timeframes:
                    key = f"{symbol}_{timeframe}"
                    if key in market_data:
                        data = market_data[key]
                        if isinstance(data, pd.DataFrame) and not data.empty:
                            indicators = await self.update_indicators(symbol, timeframe, data)
                            self.state.indicators[key] = indicators
                            
        except Exception as e:
            self.logger.error(f"Error updating indicators: {str(e)}")
    
    async def _get_account_balance(self) -> Decimal:
        """Get current account balance (simplified implementation)"""
        # In a real implementation, this would query the account service
        return Decimal("10000.00")  # Default balance
    
    def _calculate_technical_indicators(self, data: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate common technical indicators
        
        Args:
            data: OHLCV data as pandas DataFrame
            
        Returns:
            Dictionary of indicator values
        """
        indicators = {}
        
        try:
            if len(data) < 20:
                return indicators
            
            # Simple Moving Averages
            indicators['sma_20'] = data['close'].rolling(20).mean().iloc[-1]
            indicators['sma_50'] = data['close'].rolling(50).mean().iloc[-1] if len(data) >= 50 else None
            
            # Exponential Moving Averages
            indicators['ema_12'] = data['close'].ewm(span=12).mean().iloc[-1]
            indicators['ema_26'] = data['close'].ewm(span=26).mean().iloc[-1]
            
            # MACD
            ema_12 = data['close'].ewm(span=12).mean()
            ema_26 = data['close'].ewm(span=26).mean()
            macd_line = ema_12 - ema_26
            signal_line = macd_line.ewm(span=9).mean()
            indicators['macd'] = macd_line.iloc[-1]
            indicators['macd_signal'] = signal_line.iloc[-1]
            indicators['macd_histogram'] = (macd_line - signal_line).iloc[-1]
            
            # RSI
            delta = data['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            indicators['rsi'] = (100 - (100 / (1 + rs))).iloc[-1]
            
            # Bollinger Bands
            sma_20 = data['close'].rolling(20).mean()
            std_20 = data['close'].rolling(20).std()
            indicators['bb_upper'] = (sma_20 + (std_20 * 2)).iloc[-1]
            indicators['bb_lower'] = (sma_20 - (std_20 * 2)).iloc[-1]
            indicators['bb_middle'] = sma_20.iloc[-1]
            
            # Average True Range (ATR)
            high_low = data['high'] - data['low']
            high_close = np.abs(data['high'] - data['close'].shift())
            low_close = np.abs(data['low'] - data['close'].shift())
            true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            indicators['atr'] = true_range.rolling(14).mean().iloc[-1]
            
            # Current price information
            indicators['current_price'] = data['close'].iloc[-1]
            indicators['current_volume'] = data['volume'].iloc[-1]
            indicators['price_change'] = data['close'].iloc[-1] - data['close'].iloc[-2]
            indicators['price_change_pct'] = (indicators['price_change'] / data['close'].iloc[-2]) * 100
            
        except Exception as e:
            self.logger.error(f"Error calculating technical indicators: {str(e)}")
        
        return indicators
    
    def _determine_signal_strength(self, confidence: float) -> SignalStrength:
        """
        Determine signal strength based on confidence level
        
        Args:
            confidence: Signal confidence (0.0 to 1.0)
            
        Returns:
            Signal strength enum
        """
        if confidence >= 0.8:
            return SignalStrength.VERY_STRONG
        elif confidence >= 0.65:
            return SignalStrength.STRONG
        elif confidence >= 0.5:
            return SignalStrength.MODERATE
        else:
            return SignalStrength.WEAK
    
    def _create_signal(
        self,
        symbol: str,
        signal_type: SignalType,
        current_price: float,
        confidence: float,
        timeframe: str,
        indicators: Dict[str, float],
        target_price: Optional[float] = None,
        stop_loss_price: Optional[float] = None,
        take_profit_price: Optional[float] = None
    ) -> TradingSignalCreate:
        """
        Create a trading signal
        
        Args:
            symbol: Trading symbol
            signal_type: Type of signal (BUY, SELL, etc.)
            current_price: Current market price
            confidence: Signal confidence (0.0 to 1.0)
            timeframe: Timeframe for the signal
            indicators: Technical indicator values
            target_price: Optional target price
            stop_loss_price: Optional stop loss price
            take_profit_price: Optional take profit price
            
        Returns:
            Trading signal creation object
        """
        strength = self._determine_signal_strength(confidence)
        
        return TradingSignalCreate(
            strategy_id=self.config.id,
            symbol=symbol,
            signal_type=signal_type,
            strength=strength,
            confidence=Decimal(str(confidence)),
            current_price=Decimal(str(current_price)),
            target_price=Decimal(str(target_price)) if target_price else None,
            stop_loss_price=Decimal(str(stop_loss_price)) if stop_loss_price else None,
            take_profit_price=Decimal(str(take_profit_price)) if take_profit_price else None,
            timeframe=timeframe,
            indicators=indicators,
            market_conditions={
                "timestamp": datetime.utcnow().isoformat(),
                "strategy_type": self.strategy_type
            }
        )
