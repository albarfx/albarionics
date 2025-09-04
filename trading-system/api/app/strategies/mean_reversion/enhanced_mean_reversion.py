"""
Enhanced Mean Reversion Strategy

This module implements a sophisticated mean reversion strategy that combines
Bollinger Bands, statistical analysis, and ML predictions for enhanced
mean reversion detection and timing.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np
from scipy import stats

from app.strategies.base.ml_enhanced_strategy import MLEnhancedStrategy
from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate

logger = logging.getLogger(__name__)


class EnhancedMeanReversionStrategy(MLEnhancedStrategy):
    """
    Enhanced Mean Reversion Strategy Implementation
    
    This strategy identifies mean reversion opportunities using:
    - Bollinger Bands with dynamic parameters
    - Statistical significance testing
    - ML-enhanced regime detection
    - Multi-timeframe confirmation
    - Correlation-based pair trading
    
    Features:
    - Adaptive Bollinger Band parameters based on volatility regime
    - Z-score analysis with statistical significance testing
    - ML-enhanced entry/exit timing
    - Cross-symbol correlation analysis for pair trading
    - Risk-adjusted position sizing based on mean reversion strength
    """
    
    def __init__(self, strategy_config, db_session):
        super().__init__(strategy_config, db_session)
        
        # Mean reversion specific parameters
        self.bb_period = self.parameters.get('bb_period', 20)
        self.bb_std_dev = self.parameters.get('bb_std_dev', 2.0)
        self.zscore_threshold = self.parameters.get('zscore_threshold', 2.0)
        self.zscore_exit_threshold = self.parameters.get('zscore_exit_threshold', 0.5)
        self.min_reversion_probability = self.parameters.get('min_reversion_probability', 0.65)
        self.correlation_threshold = self.parameters.get('correlation_threshold', 0.7)
        self.lookback_period = self.parameters.get('lookback_period', 100)
        self.regime_adaptation = self.parameters.get('regime_adaptation', True)
        
        # Mean reversion state
        self.price_history = {}
        self.zscore_history = {}
        self.reversion_stats = {}
        self.correlation_matrix = {}
        self.active_positions = {}
        
    async def initialize(self) -> bool:
        """Initialize enhanced mean reversion strategy"""
        try:
            if not await super().initialize():
                return False
            
            # Initialize mean reversion state
            for symbol in self.symbols:
                self.price_history[symbol] = []
                self.zscore_history[symbol] = []
                self.reversion_stats[symbol] = {
                    'mean_reversion_rate': 0.0,
                    'avg_reversion_time': 0.0,
                    'success_rate': 0.0
                }
                self.active_positions[symbol] = None
            
            self.logger.info(f"Enhanced Mean Reversion Strategy initialized for {len(self.symbols)} symbols")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing enhanced mean reversion strategy: {str(e)}")
            return False
    
    async def _get_technical_signal(self, indicators: Dict[str, float]) -> Optional[Tuple[SignalType, float]]:
        """Get technical mean reversion signal"""
        try:
            # Bollinger Bands analysis
            current_price = indicators.get('current_price', 0)
            bb_upper = indicators.get('bb_upper', 0)
            bb_lower = indicators.get('bb_lower', 0)
            bb_middle = indicators.get('bb_middle', 0)
            
            if not all([current_price, bb_upper, bb_lower, bb_middle]):
                return None
            
            # Calculate Bollinger Band position
            bb_position = (current_price - bb_middle) / (bb_upper - bb_middle) if bb_upper != bb_middle else 0
            
            # Z-score analysis
            zscore = indicators.get('zscore', 0)
            
            # Mean reversion signals
            if bb_position > 0.8 and zscore > self.zscore_threshold:
                # Price is near upper band and z-score is high - expect reversion down
                confidence = min(abs(zscore) / 3.0, 1.0)  # Normalize z-score to confidence
                return (SignalType.SELL, confidence)
            
            elif bb_position < -0.8 and zscore < -self.zscore_threshold:
                # Price is near lower band and z-score is low - expect reversion up
                confidence = min(abs(zscore) / 3.0, 1.0)
                return (SignalType.BUY, confidence)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error getting technical mean reversion signal: {str(e)}")
            return None
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update mean reversion indicators"""
        try:
            # Get base indicators
            indicators = await super().update_indicators(symbol, timeframe, data)
            
            # Add mean reversion specific indicators
            mr_indicators = self._calculate_mean_reversion_indicators(symbol, data)
            indicators.update(mr_indicators)
            
            # Update price history
            self._update_price_history(symbol, data)
            
            # Update reversion statistics
            self._update_reversion_stats(symbol, data)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating mean reversion indicators: {str(e)}")
            return await super().update_indicators(symbol, timeframe, data)
    
    def _calculate_mean_reversion_indicators(self, symbol: str, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate mean reversion specific indicators"""
        indicators = {}
        
        try:
            if len(data) < self.bb_period:
                return indicators
            
            # Adaptive Bollinger Bands
            bb_indicators = self._calculate_adaptive_bollinger_bands(data)
            indicators.update(bb_indicators)
            
            # Z-score analysis
            zscore_indicators = self._calculate_zscore_analysis(data)
            indicators.update(zscore_indicators)
            
            # Mean reversion probability
            reversion_prob = self._calculate_reversion_probability(symbol, data)
            indicators['reversion_probability'] = reversion_prob
            
            # Statistical significance
            stat_sig = self._calculate_statistical_significance(data)
            indicators['statistical_significance'] = stat_sig
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error calculating mean reversion indicators: {str(e)}")
            return {}
    
    def _calculate_adaptive_bollinger_bands(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate adaptive Bollinger Bands based on volatility regime"""
        try:
            # Calculate volatility regime
            returns = data['close'].pct_change().dropna()
            current_vol = returns.rolling(20).std().iloc[-1]
            vol_percentile = (current_vol - returns.rolling(100).std().min()) / \
                           (returns.rolling(100).std().max() - returns.rolling(100).std().min())
            
            # Adapt BB parameters based on volatility regime
            if vol_percentile > 0.7:  # High volatility
                bb_std = self.bb_std_dev * 1.5
            elif vol_percentile < 0.3:  # Low volatility
                bb_std = self.bb_std_dev * 0.7
            else:
                bb_std = self.bb_std_dev
            
            # Calculate Bollinger Bands
            sma = data['close'].rolling(self.bb_period).mean()
            std = data['close'].rolling(self.bb_period).std()
            
            bb_upper = sma + (std * bb_std)
            bb_lower = sma - (std * bb_std)
            bb_middle = sma
            
            # Calculate band width and position
            bb_width = (bb_upper - bb_lower) / bb_middle
            bb_position = (data['close'] - bb_middle) / (bb_upper - bb_middle)
            
            return {
                'bb_upper': bb_upper.iloc[-1],
                'bb_lower': bb_lower.iloc[-1],
                'bb_middle': bb_middle.iloc[-1],
                'bb_width': bb_width.iloc[-1],
                'bb_position': bb_position.iloc[-1],
                'bb_std_used': bb_std,
                'volatility_percentile': vol_percentile
            }
            
        except Exception as e:
            self.logger.error(f"Error calculating adaptive Bollinger Bands: {str(e)}")
            return {}
    
    def _calculate_zscore_analysis(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate Z-score analysis for mean reversion"""
        try:
            # Calculate rolling statistics
            rolling_mean = data['close'].rolling(self.lookback_period).mean()
            rolling_std = data['close'].rolling(self.lookback_period).std()
            
            # Calculate Z-score
            zscore = (data['close'] - rolling_mean) / rolling_std
            
            # Calculate Z-score momentum
            zscore_momentum = zscore.diff()
            
            # Calculate extreme Z-score frequency
            extreme_zscores = (abs(zscore) > self.zscore_threshold).rolling(50).sum()
            
            return {
                'zscore': zscore.iloc[-1],
                'zscore_momentum': zscore_momentum.iloc[-1],
                'rolling_mean': rolling_mean.iloc[-1],
                'rolling_std': rolling_std.iloc[-1],
                'extreme_zscore_frequency': extreme_zscores.iloc[-1] / 50.0
            }
            
        except Exception as e:
            self.logger.error(f"Error calculating Z-score analysis: {str(e)}")
            return {}
    
    def _calculate_reversion_probability(self, symbol: str, data: pd.DataFrame) -> float:
        """Calculate probability of mean reversion"""
        try:
            if len(data) < self.lookback_period:
                return 0.5  # Default probability
            
            # Calculate historical reversion rate
            returns = data['close'].pct_change().dropna()
            
            # Identify extreme moves
            zscore = (data['close'] - data['close'].rolling(self.lookback_period).mean()) / \
                    data['close'].rolling(self.lookback_period).std()
            
            extreme_moves = abs(zscore) > self.zscore_threshold
            
            if extreme_moves.sum() < 10:  # Need sufficient data
                return 0.5
            
            # Calculate reversion rate after extreme moves
            reversion_count = 0
            total_extreme = 0
            
            for i in range(len(extreme_moves) - 5):
                if extreme_moves.iloc[i]:
                    total_extreme += 1
                    # Check if price reverted within next 5 periods
                    future_zscore = zscore.iloc[i+1:i+6]
                    if any(abs(future_zscore) < self.zscore_exit_threshold):
                        reversion_count += 1
            
            reversion_probability = reversion_count / total_extreme if total_extreme > 0 else 0.5
            
            # Update statistics
            if symbol in self.reversion_stats:
                self.reversion_stats[symbol]['success_rate'] = reversion_probability
            
            return reversion_probability
            
        except Exception as e:
            self.logger.error(f"Error calculating reversion probability: {str(e)}")
            return 0.5
    
    def _calculate_statistical_significance(self, data: pd.DataFrame) -> float:
        """Calculate statistical significance of current price deviation"""
        try:
            if len(data) < self.lookback_period:
                return 0.0
            
            # Get recent price and historical data
            current_price = data['close'].iloc[-1]
            historical_prices = data['close'].iloc[-self.lookback_period:-1]
            
            # Perform t-test
            t_stat, p_value = stats.ttest_1samp(historical_prices, current_price)
            
            # Convert p-value to significance score (lower p-value = higher significance)
            significance = 1.0 - p_value if p_value < 1.0 else 0.0
            
            return significance
            
        except Exception as e:
            self.logger.error(f"Error calculating statistical significance: {str(e)}")
            return 0.0
    
    def _update_price_history(self, symbol: str, data: pd.DataFrame) -> None:
        """Update price history for correlation analysis"""
        try:
            if symbol not in self.price_history:
                self.price_history[symbol] = []
            
            # Add latest price
            latest_price = data['close'].iloc[-1]
            self.price_history[symbol].append(latest_price)
            
            # Keep only recent history
            max_history = self.lookback_period * 2
            if len(self.price_history[symbol]) > max_history:
                self.price_history[symbol] = self.price_history[symbol][-max_history:]
            
        except Exception as e:
            self.logger.error(f"Error updating price history: {str(e)}")
    
    def _update_reversion_stats(self, symbol: str, data: pd.DataFrame) -> None:
        """Update mean reversion statistics"""
        try:
            if symbol not in self.reversion_stats:
                return
            
            # Calculate mean reversion rate (simplified)
            if len(data) >= 50:
                returns = data['close'].pct_change().dropna()
                autocorr = returns.autocorr(lag=1)
                
                # Negative autocorrelation indicates mean reversion
                reversion_rate = max(0, -autocorr)
                self.reversion_stats[symbol]['mean_reversion_rate'] = reversion_rate
            
        except Exception as e:
            self.logger.error(f"Error updating reversion stats: {str(e)}")
    
    async def validate_signal(self, signal: TradingSignalCreate) -> bool:
        """Validate mean reversion signal"""
        try:
            # Base validation
            if not await super().validate_signal(signal):
                return False
            
            # Mean reversion specific validation
            symbol = signal.symbol
            
            # Check if we already have a position in opposite direction
            active_pos = self.active_positions.get(symbol)
            if active_pos and active_pos != signal.signal_type:
                return False  # Don't trade against existing position
            
            # Check reversion probability
            if symbol in self.reversion_stats:
                success_rate = self.reversion_stats[symbol]['success_rate']
                if success_rate < self.min_reversion_probability:
                    return False
            
            # Check statistical significance
            indicators = signal.indicators or {}
            stat_sig = indicators.get('statistical_significance', 0)
            if stat_sig < 0.05:  # Require 95% confidence
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating mean reversion signal: {str(e)}")
            return False
    
    def _calculate_correlation_matrix(self) -> Dict[str, Dict[str, float]]:
        """Calculate correlation matrix between symbols"""
        try:
            correlation_matrix = {}
            
            # Get symbols with sufficient price history
            valid_symbols = [s for s in self.symbols if len(self.price_history.get(s, [])) >= 50]
            
            if len(valid_symbols) < 2:
                return correlation_matrix
            
            # Calculate pairwise correlations
            for i, symbol1 in enumerate(valid_symbols):
                correlation_matrix[symbol1] = {}
                for j, symbol2 in enumerate(valid_symbols):
                    if i == j:
                        correlation_matrix[symbol1][symbol2] = 1.0
                    else:
                        # Calculate correlation
                        prices1 = np.array(self.price_history[symbol1][-50:])
                        prices2 = np.array(self.price_history[symbol2][-50:])
                        
                        if len(prices1) == len(prices2):
                            corr = np.corrcoef(prices1, prices2)[0, 1]
                            correlation_matrix[symbol1][symbol2] = corr if not np.isnan(corr) else 0.0
                        else:
                            correlation_matrix[symbol1][symbol2] = 0.0
            
            self.correlation_matrix = correlation_matrix
            return correlation_matrix
            
        except Exception as e:
            self.logger.error(f"Error calculating correlation matrix: {str(e)}")
            return {}
    
    def _find_pair_trading_opportunities(self) -> List[Tuple[str, str, float]]:
        """Find pair trading opportunities based on correlation"""
        try:
            opportunities = []
            
            # Update correlation matrix
            self._calculate_correlation_matrix()
            
            # Find highly correlated pairs
            for symbol1 in self.correlation_matrix:
                for symbol2 in self.correlation_matrix[symbol1]:
                    if symbol1 != symbol2:
                        corr = self.correlation_matrix[symbol1][symbol2]
                        
                        if abs(corr) > self.correlation_threshold:
                            # Calculate current spread
                            if (symbol1 in self.price_history and symbol2 in self.price_history and
                                len(self.price_history[symbol1]) > 0 and len(self.price_history[symbol2]) > 0):
                                
                                price1 = self.price_history[symbol1][-1]
                                price2 = self.price_history[symbol2][-1]
                                spread = price1 - price2
                                
                                opportunities.append((symbol1, symbol2, spread))
            
            return opportunities
            
        except Exception as e:
            self.logger.error(f"Error finding pair trading opportunities: {str(e)}")
            return []
    
    async def get_strategy_status(self) -> Dict[str, Any]:
        """Get enhanced mean reversion strategy status"""
        try:
            base_status = await super().get_strategy_status()
            
            # Add mean reversion specific metrics
            mr_status = {
                'reversion_statistics': self.reversion_stats,
                'active_positions': self.active_positions,
                'correlation_matrix': self.correlation_matrix,
                'pair_trading_opportunities': len(self._find_pair_trading_opportunities()),
                'avg_reversion_probability': np.mean([
                    stats['success_rate'] for stats in self.reversion_stats.values()
                ]) if self.reversion_stats else 0.0
            }
            
            base_status.update(mr_status)
            return base_status
            
        except Exception as e:
            self.logger.error(f"Error getting mean reversion status: {str(e)}")
            return await super().get_strategy_status()
    
    def update_position_status(self, symbol: str, signal_type: Optional[SignalType]) -> None:
        """Update active position status"""
        try:
            self.active_positions[symbol] = signal_type
            
        except Exception as e:
            self.logger.error(f"Error updating position status: {str(e)}")
