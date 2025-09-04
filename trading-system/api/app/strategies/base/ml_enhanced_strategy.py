"""
ML-Enhanced Strategy Base Class

This module provides the base class for strategies that integrate
machine learning models with technical analysis for enhanced signal generation.
"""

import asyncio
import logging
from abc import abstractmethod
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from app.strategies.base.strategy_base import BaseStrategy
from app.models.strategy import SignalType, SignalStrength
from app.schemas.strategy import TradingSignalCreate
from app.ml.infrastructure.model_manager import ModelManager
from app.ml.infrastructure.feature_engine import FeatureEngine
from app.ml.infrastructure.inference_engine import InferenceEngine
from app.ml.models.price_prediction import PricePredictionModel
from app.ml.models.volatility_forecasting import VolatilityForecastingModel
from app.ml.models.market_regime import MarketRegimeModel

logger = logging.getLogger(__name__)


class MLEnhancedStrategy(BaseStrategy):
    """
    ML-Enhanced Strategy Base Class
    
    Combines technical analysis with machine learning predictions
    for enhanced signal generation and risk management.
    """
    
    def __init__(self, strategy_config, db_session: AsyncSession):
        super().__init__(strategy_config, db_session)
        
        # ML Infrastructure
        self.model_manager = None
        self.feature_engine = None
        self.inference_engine = None
        
        # ML Models
        self.price_model = None
        self.volatility_model = None
        self.regime_model = None
        
        # ML Configuration
        self.ml_weight = self.parameters.get('ml_weight', 0.4)  # Weight of ML vs technical signals
        self.min_ml_confidence = self.parameters.get('min_ml_confidence', 0.6)
        self.regime_adaptation = self.parameters.get('regime_adaptation', True)
        
        # ML State
        self.ml_predictions = {}
        self.current_regime = 'NORMAL'
        self.regime_confidence = 0.0
        
    async def initialize(self) -> bool:
        """Initialize ML-enhanced strategy"""
        try:
            # Initialize base strategy
            if not await super().initialize():
                return False
            
            # Initialize ML infrastructure
            await self._initialize_ml_infrastructure()
            
            self.logger.info(f"ML-Enhanced Strategy initialized: {self.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing ML-enhanced strategy: {str(e)}")
            return False
    
    async def _initialize_ml_infrastructure(self) -> None:
        """Initialize ML models and infrastructure"""
        try:
            # Initialize ML infrastructure
            self.model_manager = ModelManager()
            self.feature_engine = FeatureEngine()
            self.inference_engine = InferenceEngine(
                model_manager=self.model_manager,
                feature_engine=self.feature_engine
            )
            
            # Initialize ML models
            self.price_model = PricePredictionModel(
                model_manager=self.model_manager,
                feature_engine=self.feature_engine,
                inference_engine=self.inference_engine
            )
            
            self.volatility_model = VolatilityForecastingModel(
                model_manager=self.model_manager,
                feature_engine=self.feature_engine,
                inference_engine=self.inference_engine
            )
            
            self.regime_model = MarketRegimeModel(
                model_manager=self.model_manager,
                feature_engine=self.feature_engine,
                inference_engine=self.inference_engine
            )
            
            self.logger.info("ML infrastructure initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Error initializing ML infrastructure: {str(e)}")
            # Continue without ML if initialization fails
            self.ml_weight = 0.0
    
    async def generate_signals(self, market_data: Dict[str, Any]) -> List[TradingSignalCreate]:
        """Generate ML-enhanced trading signals"""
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
                    
                    # Generate combined signal
                    signal = await self._generate_enhanced_signal(
                        symbol, timeframe, data, indicators, ml_predictions
                    )
                    
                    if signal:
                        signals.append(signal)
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating ML-enhanced signals: {str(e)}")
            return []
    
    async def update_indicators(self, symbol: str, timeframe: str, data: pd.DataFrame) -> Dict[str, float]:
        """Update both technical indicators and ML predictions"""
        try:
            # Get base technical indicators
            indicators = await super().update_indicators(symbol, timeframe, data)
            
            # Add ML predictions
            ml_predictions = await self._generate_ml_predictions(symbol, timeframe, data)
            indicators.update(ml_predictions)
            
            return indicators
            
        except Exception as e:
            self.logger.error(f"Error updating ML-enhanced indicators: {str(e)}")
            return await super().update_indicators(symbol, timeframe, data)
    
    async def _generate_ml_predictions(
        self, 
        symbol: str, 
        timeframe: str, 
        data: pd.DataFrame
    ) -> Dict[str, float]:
        """Generate ML predictions for the given data"""
        predictions = {}
        
        try:
            if len(data) < 50:  # Need sufficient data for ML
                return predictions
            
            # Price prediction
            if self.price_model:
                try:
                    price_pred = await self._predict_price(symbol, data)
                    predictions.update(price_pred)
                except Exception as e:
                    self.logger.warning(f"Price prediction failed: {str(e)}")
            
            # Volatility prediction
            if self.volatility_model:
                try:
                    vol_pred = await self._predict_volatility(symbol, data)
                    predictions.update(vol_pred)
                except Exception as e:
                    self.logger.warning(f"Volatility prediction failed: {str(e)}")
            
            # Market regime detection
            if self.regime_model:
                try:
                    regime_pred = await self._detect_market_regime(symbol, data)
                    predictions.update(regime_pred)
                    
                    # Update current regime
                    self.current_regime = regime_pred.get('regime', 'NORMAL')
                    self.regime_confidence = regime_pred.get('regime_confidence', 0.0)
                except Exception as e:
                    self.logger.warning(f"Regime detection failed: {str(e)}")
            
            return predictions
            
        except Exception as e:
            self.logger.error(f"Error generating ML predictions: {str(e)}")
            return {}
    
    async def _predict_price(self, symbol: str, data: pd.DataFrame) -> Dict[str, float]:
        """Generate price predictions"""
        try:
            # Prepare features for price prediction
            features = self.feature_engine.prepare_features(data)
            
            # Generate prediction (simplified - would use actual ML model)
            current_price = data['close'].iloc[-1]
            price_change_pct = (data['close'].iloc[-1] - data['close'].iloc[-2]) / data['close'].iloc[-2]
            
            # Simple momentum-based prediction (placeholder for actual ML)
            predicted_direction = 1 if price_change_pct > 0 else -1
            confidence = min(abs(price_change_pct) * 100, 1.0)
            
            # Calculate predicted price (1-period ahead)
            volatility = data['close'].rolling(20).std().iloc[-1] / current_price
            predicted_price = current_price * (1 + predicted_direction * volatility * 0.1)
            
            return {
                'ml_price_prediction': predicted_price,
                'ml_price_direction': predicted_direction,
                'ml_price_confidence': confidence,
                'ml_expected_return': predicted_direction * volatility * 0.1
            }
            
        except Exception as e:
            self.logger.error(f"Error in price prediction: {str(e)}")
            return {}
    
    async def _predict_volatility(self, symbol: str, data: pd.DataFrame) -> Dict[str, float]:
        """Generate volatility predictions"""
        try:
            # Calculate historical volatility
            returns = data['close'].pct_change().dropna()
            current_vol = returns.rolling(20).std().iloc[-1] * np.sqrt(252)  # Annualized
            
            # Simple volatility prediction (placeholder for actual ML)
            vol_trend = returns.rolling(5).std().iloc[-1] - returns.rolling(20).std().iloc[-1]
            predicted_vol = current_vol * (1 + vol_trend * 0.1)
            
            # Volatility regime
            vol_percentile = (current_vol - returns.rolling(100).std().min()) / \
                           (returns.rolling(100).std().max() - returns.rolling(100).std().min())
            
            vol_regime = 'HIGH' if vol_percentile > 0.7 else 'LOW' if vol_percentile < 0.3 else 'NORMAL'
            
            return {
                'ml_volatility_prediction': predicted_vol,
                'ml_current_volatility': current_vol,
                'ml_volatility_regime': hash(vol_regime) % 3,  # Convert to numeric
                'ml_volatility_percentile': vol_percentile
            }
            
        except Exception as e:
            self.logger.error(f"Error in volatility prediction: {str(e)}")
            return {}
    
    async def _detect_market_regime(self, symbol: str, data: pd.DataFrame) -> Dict[str, float]:
        """Detect current market regime"""
        try:
            # Calculate regime indicators
            returns = data['close'].pct_change().dropna()
            
            # Trend strength
            sma_20 = data['close'].rolling(20).mean()
            sma_50 = data['close'].rolling(50).mean()
            trend_strength = (sma_20.iloc[-1] - sma_50.iloc[-1]) / sma_50.iloc[-1]
            
            # Volatility level
            volatility = returns.rolling(20).std().iloc[-1]
            vol_percentile = (volatility - returns.rolling(100).std().min()) / \
                           (returns.rolling(100).std().max() - returns.rolling(100).std().min())
            
            # Market regime classification (simplified)
            if abs(trend_strength) > 0.02 and vol_percentile < 0.5:
                regime = 'TRENDING'
                confidence = min(abs(trend_strength) * 50, 1.0)
            elif vol_percentile > 0.7:
                regime = 'VOLATILE'
                confidence = vol_percentile
            else:
                regime = 'NORMAL'
                confidence = 0.6
            
            return {
                'ml_market_regime': hash(regime) % 3,  # Convert to numeric
                'ml_regime_confidence': confidence,
                'ml_trend_strength': trend_strength,
                'ml_volatility_level': vol_percentile
            }
            
        except Exception as e:
            self.logger.error(f"Error in regime detection: {str(e)}")
            return {}
    
    async def _generate_enhanced_signal(
        self,
        symbol: str,
        timeframe: str,
        data: pd.DataFrame,
        indicators: Dict[str, float],
        ml_predictions: Dict[str, float]
    ) -> Optional[TradingSignalCreate]:
        """Generate signal combining technical and ML analysis"""
        try:
            # Get technical signal
            technical_signal = await self._get_technical_signal(indicators)
            if not technical_signal:
                return None
            
            tech_type, tech_confidence = technical_signal
            
            # Get ML signal
            ml_signal = self._get_ml_signal(ml_predictions)
            if not ml_signal:
                # Fall back to technical signal only
                return await self._create_technical_signal(
                    symbol, timeframe, data, indicators, tech_type, tech_confidence
                )
            
            ml_type, ml_confidence = ml_signal
            
            # Combine signals
            combined_signal = self._combine_signals(
                (tech_type, tech_confidence),
                (ml_type, ml_confidence)
            )
            
            if not combined_signal:
                return None
            
            final_type, final_confidence = combined_signal
            
            # Apply regime-based adjustments
            if self.regime_adaptation:
                final_confidence = self._adjust_for_regime(final_confidence, ml_predictions)
            
            # Create enhanced signal
            return await self._create_enhanced_signal(
                symbol, timeframe, data, indicators, ml_predictions,
                final_type, final_confidence
            )
            
        except Exception as e:
            self.logger.error(f"Error generating enhanced signal: {str(e)}")
            return None
    
    @abstractmethod
    async def _get_technical_signal(self, indicators: Dict[str, float]) -> Optional[Tuple[SignalType, float]]:
        """Get technical analysis signal - must be implemented by subclasses"""
        pass
    
    def _get_ml_signal(self, ml_predictions: Dict[str, float]) -> Optional[Tuple[SignalType, float]]:
        """Extract ML signal from predictions"""
        try:
            ml_direction = ml_predictions.get('ml_price_direction', 0)
            ml_confidence = ml_predictions.get('ml_price_confidence', 0)
            
            if ml_confidence < self.min_ml_confidence:
                return None
            
            signal_type = SignalType.BUY if ml_direction > 0 else SignalType.SELL
            return (signal_type, ml_confidence)
            
        except Exception as e:
            self.logger.error(f"Error extracting ML signal: {str(e)}")
            return None
    
    def _combine_signals(
        self,
        technical_signal: Tuple[SignalType, float],
        ml_signal: Tuple[SignalType, float]
    ) -> Optional[Tuple[SignalType, float]]:
        """Combine technical and ML signals"""
        try:
            tech_type, tech_conf = technical_signal
            ml_type, ml_conf = ml_signal
            
            # Check signal agreement
            if tech_type != ml_type:
                # Conflicting signals - use weighted approach
                tech_weight = 1.0 - self.ml_weight
                ml_weight = self.ml_weight
                
                tech_score = tech_conf * tech_weight * (1 if tech_type == SignalType.BUY else -1)
                ml_score = ml_conf * ml_weight * (1 if ml_type == SignalType.BUY else -1)
                
                combined_score = tech_score + ml_score
                
                if abs(combined_score) < 0.3:  # Too weak combined signal
                    return None
                
                final_type = SignalType.BUY if combined_score > 0 else SignalType.SELL
                final_confidence = abs(combined_score)
            else:
                # Agreeing signals - combine confidences
                final_type = tech_type
                final_confidence = (tech_conf * (1.0 - self.ml_weight) + ml_conf * self.ml_weight)
            
            return (final_type, min(final_confidence, 1.0))
            
        except Exception as e:
            self.logger.error(f"Error combining signals: {str(e)}")
            return None
    
    def _adjust_for_regime(self, confidence: float, ml_predictions: Dict[str, float]) -> float:
        """Adjust signal confidence based on market regime"""
        try:
            regime_confidence = ml_predictions.get('ml_regime_confidence', 0.6)
            volatility_level = ml_predictions.get('ml_volatility_level', 0.5)
            
            # Reduce confidence in high volatility regimes
            if volatility_level > 0.7:
                confidence *= 0.8
            
            # Adjust based on regime confidence
            confidence *= (0.5 + regime_confidence * 0.5)
            
            return min(confidence, 1.0)
            
        except Exception as e:
            self.logger.error(f"Error adjusting for regime: {str(e)}")
            return confidence
    
    async def _create_technical_signal(
        self,
        symbol: str,
        timeframe: str,
        data: pd.DataFrame,
        indicators: Dict[str, float],
        signal_type: SignalType,
        confidence: float
    ) -> TradingSignalCreate:
        """Create signal from technical analysis only"""
        current_price = indicators.get('current_price', data['close'].iloc[-1])
        atr = indicators.get('atr', current_price * 0.01)
        
        # Calculate targets
        if signal_type == SignalType.BUY:
            target_price = current_price + (atr * 2)
            stop_loss_price = current_price - atr
        else:
            target_price = current_price - (atr * 2)
            stop_loss_price = current_price + atr
        
        return self._create_signal(
            symbol=symbol,
            signal_type=signal_type,
            current_price=current_price,
            confidence=confidence,
            timeframe=timeframe,
            indicators=indicators,
            target_price=target_price,
            stop_loss_price=stop_loss_price
        )
    
    async def _create_enhanced_signal(
        self,
        symbol: str,
        timeframe: str,
        data: pd.DataFrame,
        indicators: Dict[str, float],
        ml_predictions: Dict[str, float],
        signal_type: SignalType,
        confidence: float
    ) -> TradingSignalCreate:
        """Create ML-enhanced signal"""
        current_price = indicators.get('current_price', data['close'].iloc[-1])
        
        # Use ML predictions for better target/stop calculation
        predicted_volatility = ml_predictions.get('ml_volatility_prediction', 0.02)
        expected_return = ml_predictions.get('ml_expected_return', 0.01)
        
        # Dynamic risk-reward based on ML predictions
        risk_multiplier = max(predicted_volatility * 100, 1.0)
        reward_multiplier = max(abs(expected_return) * 200, 2.0)
        
        if signal_type == SignalType.BUY:
            stop_loss_price = current_price * (1 - predicted_volatility * risk_multiplier)
            target_price = current_price * (1 + abs(expected_return) * reward_multiplier)
        else:
            stop_loss_price = current_price * (1 + predicted_volatility * risk_multiplier)
            target_price = current_price * (1 - abs(expected_return) * reward_multiplier)
        
        # Combine indicators and ML predictions
        enhanced_indicators = {**indicators, **ml_predictions}
        
        return self._create_signal(
            symbol=symbol,
            signal_type=signal_type,
            current_price=current_price,
            confidence=confidence,
            timeframe=timeframe,
            indicators=enhanced_indicators,
            target_price=target_price,
            stop_loss_price=stop_loss_price
        )
