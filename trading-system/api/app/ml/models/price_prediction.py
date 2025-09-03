"""
Price Prediction Model

Advanced machine learning model for predicting future price movements
using technical indicators, market data, and ensemble methods.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.svm import SVR
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
import joblib
import asyncio
from concurrent.futures import ThreadPoolExecutor

from ..infrastructure.model_manager import ModelManager
from ..infrastructure.feature_engine import FeatureEngine
from ..infrastructure.inference_engine import InferenceEngine

logger = logging.getLogger(__name__)

@dataclass
class PricePredictionConfig:
    """Configuration for price prediction model"""
    lookback_periods: int = 60
    prediction_horizons: List[int] = None  # [1, 5, 15, 30] minutes
    feature_sets: List[str] = None  # ['technical', 'price', 'volume', 'statistical']
    ensemble_models: List[str] = None  # ['rf', 'gb', 'svr', 'ridge']
    train_test_split: float = 0.8
    cross_validation_folds: int = 5
    retrain_frequency_hours: int = 24
    confidence_threshold: float = 0.7
    max_prediction_age_minutes: int = 5
    
    def __post_init__(self):
        if self.prediction_horizons is None:
            self.prediction_horizons = [1, 5, 15, 30]
        if self.feature_sets is None:
            self.feature_sets = ['technical', 'price', 'volume', 'statistical']
        if self.ensemble_models is None:
            self.ensemble_models = ['rf', 'gb', 'svr', 'ridge']

@dataclass
class PricePrediction:
    """Price prediction result"""
    symbol: str
    current_price: float
    predictions: Dict[int, float]  # horizon -> predicted_price
    confidence_scores: Dict[int, float]  # horizon -> confidence
    direction: str  # 'up', 'down', 'neutral'
    strength: float  # 0.0 to 1.0
    features_used: List[str]
    model_version: str
    prediction_time: datetime
    expires_at: datetime

class PricePredictionModel:
    """
    Advanced price prediction model using ensemble methods
    and comprehensive feature engineering.
    """
    
    def __init__(self, config: Optional[PricePredictionConfig] = None):
        self.config = config or PricePredictionConfig()
        self.model_manager = ModelManager()
        self.feature_engine = FeatureEngine()
        self.inference_engine = InferenceEngine(
            model_manager=self.model_manager,
            feature_engine=self.feature_engine
        )
        
        # Model components
        self.models: Dict[str, Dict[int, Any]] = {}  # model_type -> horizon -> model
        self.feature_importance: Dict[str, Dict[int, Dict[str, float]]] = {}
        self.performance_metrics: Dict[str, Dict[int, Dict[str, float]]] = {}
        
        # Prediction cache
        self.prediction_cache: Dict[str, PricePrediction] = {}
        
        # Thread pool for CPU-intensive operations
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        logger.info(f"Initialized PricePredictionModel with config: {self.config}")
    
    async def train_model(self, 
                         symbol: str, 
                         market_data: pd.DataFrame,
                         retrain: bool = False) -> Dict[str, Any]:
        """
        Train price prediction models for all horizons and ensemble methods.
        
        Args:
            symbol: Trading symbol
            market_data: Historical market data with OHLCV
            retrain: Whether to retrain existing models
            
        Returns:
            Training results and performance metrics
        """
        try:
            logger.info(f"Training price prediction model for {symbol}")
            
            # Prepare features and targets
            features_df = await self._prepare_features(market_data)
            targets_dict = self._prepare_targets(market_data)
            
            results = {
                'symbol': symbol,
                'training_time': datetime.utcnow(),
                'models_trained': [],
                'performance': {},
                'feature_importance': {}
            }
            
            # Train models for each horizon
            for horizon in self.config.prediction_horizons:
                if horizon not in targets_dict:
                    logger.warning(f"No target data for horizon {horizon}")
                    continue
                
                horizon_results = await self._train_horizon_models(
                    symbol, features_df, targets_dict[horizon], horizon
                )
                
                results['models_trained'].append(horizon)
                results['performance'][horizon] = horizon_results['performance']
                results['feature_importance'][horizon] = horizon_results['feature_importance']
            
            # Save model metadata
            model_metadata = {
                'symbol': symbol,
                'model_type': 'price_prediction',
                'version': f"v{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                'training_data_size': len(market_data),
                'features_count': len(features_df.columns),
                'horizons': self.config.prediction_horizons,
                'performance': results['performance']
            }
            
            await self.model_manager.save_model_metadata(
                f"price_prediction_{symbol}", model_metadata
            )
            
            logger.info(f"Successfully trained price prediction model for {symbol}")
            return results
            
        except Exception as e:
            logger.error(f"Error training price prediction model: {e}")
            raise
    
    async def predict_price(self, 
                           symbol: str, 
                           current_data: pd.DataFrame,
                           use_cache: bool = True) -> PricePrediction:
        """
        Generate price predictions for all configured horizons.
        
        Args:
            symbol: Trading symbol
            current_data: Recent market data for feature generation
            use_cache: Whether to use cached predictions
            
        Returns:
            Price prediction with confidence scores
        """
        try:
            # Check cache first
            cache_key = f"{symbol}_{current_data.index[-1]}"
            if use_cache and cache_key in self.prediction_cache:
                cached_pred = self.prediction_cache[cache_key]
                if cached_pred.expires_at > datetime.utcnow():
                    return cached_pred
            
            # Prepare features
            features_df = await self._prepare_features(current_data)
            latest_features = features_df.iloc[-1:].values
            
            current_price = float(current_data['close'].iloc[-1])
            predictions = {}
            confidence_scores = {}
            
            # Generate predictions for each horizon
            for horizon in self.config.prediction_horizons:
                if symbol not in self.models or horizon not in self.models[symbol]:
                    logger.warning(f"No trained model for {symbol} horizon {horizon}")
                    continue
                
                horizon_pred, confidence = await self._predict_horizon(
                    symbol, latest_features, horizon
                )
                
                predictions[horizon] = horizon_pred
                confidence_scores[horizon] = confidence
            
            # Determine overall direction and strength
            direction, strength = self._analyze_predictions(predictions, current_price)
            
            # Create prediction result
            prediction = PricePrediction(
                symbol=symbol,
                current_price=current_price,
                predictions=predictions,
                confidence_scores=confidence_scores,
                direction=direction,
                strength=strength,
                features_used=list(features_df.columns),
                model_version=f"ensemble_{len(self.config.ensemble_models)}",
                prediction_time=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(
                    minutes=self.config.max_prediction_age_minutes
                )
            )
            
            # Cache prediction
            self.prediction_cache[cache_key] = prediction
            
            return prediction
            
        except Exception as e:
            logger.error(f"Error generating price prediction: {e}")
            raise
    
    async def evaluate_model(self, 
                            symbol: str, 
                            test_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Evaluate model performance on test data.
        
        Args:
            symbol: Trading symbol
            test_data: Test market data
            
        Returns:
            Evaluation metrics and analysis
        """
        try:
            logger.info(f"Evaluating price prediction model for {symbol}")
            
            # Prepare test features and targets
            features_df = await self._prepare_features(test_data)
            targets_dict = self._prepare_targets(test_data)
            
            evaluation_results = {
                'symbol': symbol,
                'evaluation_time': datetime.utcnow(),
                'test_data_size': len(test_data),
                'horizons': {}
            }
            
            # Evaluate each horizon
            for horizon in self.config.prediction_horizons:
                if horizon not in targets_dict or symbol not in self.models:
                    continue
                
                horizon_eval = await self._evaluate_horizon(
                    symbol, features_df, targets_dict[horizon], horizon
                )
                
                evaluation_results['horizons'][horizon] = horizon_eval
            
            return evaluation_results
            
        except Exception as e:
            logger.error(f"Error evaluating model: {e}")
            raise
    
    async def get_feature_importance(self, symbol: str) -> Dict[int, Dict[str, float]]:
        """Get feature importance for all horizons."""
        return self.feature_importance.get(symbol, {})
    
    async def get_model_performance(self, symbol: str) -> Dict[int, Dict[str, float]]:
        """Get model performance metrics for all horizons."""
        return self.performance_metrics.get(symbol, {})
    
    # Private methods
    
    async def _prepare_features(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Prepare features using the feature engine."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self.feature_engine.create_features,
            market_data,
            self.config.feature_sets
        )
    
    def _prepare_targets(self, market_data: pd.DataFrame) -> Dict[int, pd.Series]:
        """Prepare target variables for different prediction horizons."""
        targets = {}
        
        for horizon in self.config.prediction_horizons:
            # Future price at horizon
            future_prices = market_data['close'].shift(-horizon)
            targets[horizon] = future_prices.dropna()
        
        return targets
    
    async def _train_horizon_models(self, 
                                   symbol: str, 
                                   features_df: pd.DataFrame,
                                   target: pd.Series, 
                                   horizon: int) -> Dict[str, Any]:
        """Train ensemble models for a specific horizon."""
        
        # Align features and targets
        common_index = features_df.index.intersection(target.index)
        X = features_df.loc[common_index]
        y = target.loc[common_index]
        
        # Split data
        split_idx = int(len(X) * self.config.train_test_split)
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
        
        # Initialize model storage
        if symbol not in self.models:
            self.models[symbol] = {}
        if horizon not in self.models[symbol]:
            self.models[symbol][horizon] = {}
        
        # Train ensemble models
        models_performance = {}
        feature_importance_combined = {}
        
        for model_name in self.config.ensemble_models:
            model = self._create_model(model_name)
            
            # Train model
            model.fit(X_train, y_train)
            
            # Evaluate
            y_pred = model.predict(X_test)
            performance = {
                'mse': mean_squared_error(y_test, y_pred),
                'mae': mean_absolute_error(y_test, y_pred),
                'r2': r2_score(y_test, y_pred)
            }
            
            # Cross-validation
            cv_scores = cross_val_score(
                model, X_train, y_train, 
                cv=TimeSeriesSplit(n_splits=self.config.cross_validation_folds),
                scoring='neg_mean_squared_error'
            )
            performance['cv_mse'] = -cv_scores.mean()
            performance['cv_std'] = cv_scores.std()
            
            # Feature importance
            if hasattr(model, 'feature_importances_'):
                importance = dict(zip(X.columns, model.feature_importances_))
                feature_importance_combined[model_name] = importance
            
            # Store model and performance
            self.models[symbol][horizon][model_name] = model
            models_performance[model_name] = performance
        
        # Store results
        if symbol not in self.performance_metrics:
            self.performance_metrics[symbol] = {}
        self.performance_metrics[symbol][horizon] = models_performance
        
        if symbol not in self.feature_importance:
            self.feature_importance[symbol] = {}
        self.feature_importance[symbol][horizon] = feature_importance_combined
        
        return {
            'performance': models_performance,
            'feature_importance': feature_importance_combined
        }
    
    def _create_model(self, model_name: str):
        """Create a model instance based on name."""
        models = {
            'rf': RandomForestRegressor(
                n_estimators=100, 
                max_depth=10, 
                random_state=42,
                n_jobs=-1
            ),
            'gb': GradientBoostingRegressor(
                n_estimators=100, 
                max_depth=6, 
                random_state=42
            ),
            'svr': SVR(kernel='rbf', C=1.0, gamma='scale'),
            'ridge': Ridge(alpha=1.0),
            'linear': LinearRegression()
        }
        
        return models.get(model_name, RandomForestRegressor())
    
    async def _predict_horizon(self, 
                              symbol: str, 
                              features: np.ndarray, 
                              horizon: int) -> Tuple[float, float]:
        """Generate ensemble prediction for a specific horizon."""
        
        if symbol not in self.models or horizon not in self.models[symbol]:
            raise ValueError(f"No trained models for {symbol} horizon {horizon}")
        
        predictions = []
        weights = []
        
        # Get predictions from all models
        for model_name, model in self.models[symbol][horizon].items():
            pred = model.predict(features)[0]
            predictions.append(pred)
            
            # Weight by model performance (inverse of MSE)
            performance = self.performance_metrics[symbol][horizon][model_name]
            weight = 1.0 / (1.0 + performance['mse'])
            weights.append(weight)
        
        # Weighted ensemble prediction
        weights = np.array(weights)
        weights = weights / weights.sum()
        
        ensemble_pred = np.average(predictions, weights=weights)
        
        # Calculate confidence based on prediction variance
        pred_variance = np.var(predictions)
        confidence = max(0.0, min(1.0, 1.0 - pred_variance / np.mean(predictions)**2))
        
        return float(ensemble_pred), float(confidence)
    
    def _analyze_predictions(self, 
                           predictions: Dict[int, float], 
                           current_price: float) -> Tuple[str, float]:
        """Analyze predictions to determine overall direction and strength."""
        
        if not predictions:
            return 'neutral', 0.0
        
        # Calculate price changes for each horizon
        changes = []
        for horizon, pred_price in predictions.items():
            change_pct = (pred_price - current_price) / current_price
            changes.append(change_pct)
        
        avg_change = np.mean(changes)
        change_consistency = 1.0 - np.std(changes) / (abs(avg_change) + 1e-6)
        
        # Determine direction
        if avg_change > 0.001:  # 0.1% threshold
            direction = 'up'
        elif avg_change < -0.001:
            direction = 'down'
        else:
            direction = 'neutral'
        
        # Calculate strength (0.0 to 1.0)
        strength = min(1.0, abs(avg_change) * 100 * change_consistency)
        
        return direction, float(strength)
    
    async def _evaluate_horizon(self, 
                               symbol: str, 
                               features_df: pd.DataFrame,
                               target: pd.Series, 
                               horizon: int) -> Dict[str, Any]:
        """Evaluate models for a specific horizon."""
        
        # Align data
        common_index = features_df.index.intersection(target.index)
        X = features_df.loc[common_index]
        y = target.loc[common_index]
        
        evaluation = {
            'horizon': horizon,
            'test_samples': len(X),
            'models': {}
        }
        
        # Evaluate each model
        for model_name, model in self.models[symbol][horizon].items():
            y_pred = model.predict(X)
            
            model_eval = {
                'mse': mean_squared_error(y, y_pred),
                'mae': mean_absolute_error(y, y_pred),
                'r2': r2_score(y, y_pred),
                'directional_accuracy': self._calculate_directional_accuracy(
                    y.values, y_pred, X.index, target.name
                )
            }
            
            evaluation['models'][model_name] = model_eval
        
        return evaluation
    
    def _calculate_directional_accuracy(self, 
                                      actual: np.ndarray, 
                                      predicted: np.ndarray,
                                      index: pd.Index,
                                      current_col: str) -> float:
        """Calculate directional prediction accuracy."""
        
        try:
            # Get current prices (assuming we have access to them)
            # This is a simplified version - in practice, you'd need the actual current prices
            current_prices = actual  # Placeholder
            
            actual_direction = np.sign(actual - current_prices)
            predicted_direction = np.sign(predicted - current_prices)
            
            correct_directions = (actual_direction == predicted_direction).sum()
            total_predictions = len(actual_direction)
            
            return correct_directions / total_predictions if total_predictions > 0 else 0.0
            
        except Exception:
            return 0.0
    
    def __del__(self):
        """Cleanup resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)
