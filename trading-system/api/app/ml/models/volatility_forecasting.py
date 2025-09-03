"""
Volatility Forecasting Model

Advanced machine learning model for predicting market volatility
using GARCH models, ensemble methods, and volatility-specific features.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.preprocessing import StandardScaler
import asyncio
from concurrent.futures import ThreadPoolExecutor

from ..infrastructure.model_manager import ModelManager
from ..infrastructure.feature_engine import FeatureEngine
from ..infrastructure.inference_engine import InferenceEngine

logger = logging.getLogger(__name__)

@dataclass
class VolatilityForecastingConfig:
    """Configuration for volatility forecasting model"""
    lookback_periods: int = 100
    volatility_windows: List[int] = None  # [5, 10, 20, 50] periods
    prediction_horizons: List[int] = None  # [1, 5, 10, 20] periods
    volatility_estimators: List[str] = None  # ['realized', 'garch', 'ewma']
    ensemble_models: List[str] = None  # ['rf', 'gb', 'ridge']
    train_test_split: float = 0.8
    cross_validation_folds: int = 5
    retrain_frequency_hours: int = 12
    confidence_threshold: float = 0.6
    max_prediction_age_minutes: int = 10
    garch_p: int = 1
    garch_q: int = 1
    ewma_alpha: float = 0.94
    
    def __post_init__(self):
        if self.volatility_windows is None:
            self.volatility_windows = [5, 10, 20, 50]
        if self.prediction_horizons is None:
            self.prediction_horizons = [1, 5, 10, 20]
        if self.volatility_estimators is None:
            self.volatility_estimators = ['realized', 'garch', 'ewma']
        if self.ensemble_models is None:
            self.ensemble_models = ['rf', 'gb', 'ridge']

@dataclass
class VolatilityForecast:
    """Volatility forecast result"""
    symbol: str
    current_volatility: float
    forecasts: Dict[int, float]  # horizon -> predicted_volatility
    confidence_scores: Dict[int, float]  # horizon -> confidence
    volatility_regime: str  # 'low', 'medium', 'high', 'extreme'
    trend: str  # 'increasing', 'decreasing', 'stable'
    risk_level: float  # 0.0 to 1.0
    features_used: List[str]
    model_version: str
    forecast_time: datetime
    expires_at: datetime

class VolatilityForecastingModel:
    """
    Advanced volatility forecasting model using multiple volatility estimators
    and ensemble machine learning methods.
    """
    
    def __init__(self, config: Optional[VolatilityForecastingConfig] = None):
        self.config = config or VolatilityForecastingConfig()
        self.model_manager = ModelManager()
        self.feature_engine = FeatureEngine()
        self.inference_engine = InferenceEngine(
            model_manager=self.model_manager,
            feature_engine=self.feature_engine
        )
        
        # Model components
        self.models: Dict[str, Dict[int, Any]] = {}  # symbol -> horizon -> model
        self.scalers: Dict[str, StandardScaler] = {}  # symbol -> scaler
        self.feature_importance: Dict[str, Dict[int, Dict[str, float]]] = {}
        self.performance_metrics: Dict[str, Dict[int, Dict[str, float]]] = {}
        
        # Volatility regime thresholds (will be calibrated per symbol)
        self.volatility_thresholds: Dict[str, Dict[str, float]] = {}
        
        # Forecast cache
        self.forecast_cache: Dict[str, VolatilityForecast] = {}
        
        # Thread pool for CPU-intensive operations
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        logger.info(f"Initialized VolatilityForecastingModel with config: {self.config}")
    
    async def train_model(self, 
                         symbol: str, 
                         market_data: pd.DataFrame,
                         retrain: bool = False) -> Dict[str, Any]:
        """
        Train volatility forecasting models for all horizons.
        
        Args:
            symbol: Trading symbol
            market_data: Historical market data with OHLCV
            retrain: Whether to retrain existing models
            
        Returns:
            Training results and performance metrics
        """
        try:
            logger.info(f"Training volatility forecasting model for {symbol}")
            
            # Calculate volatility features
            volatility_data = await self._calculate_volatility_features(market_data)
            
            # Prepare features and targets
            features_df = await self._prepare_volatility_features(volatility_data)
            targets_dict = self._prepare_volatility_targets(volatility_data)
            
            # Calibrate volatility regime thresholds
            self._calibrate_volatility_thresholds(symbol, volatility_data)
            
            results = {
                'symbol': symbol,
                'training_time': datetime.utcnow(),
                'models_trained': [],
                'performance': {},
                'feature_importance': {},
                'volatility_thresholds': self.volatility_thresholds.get(symbol, {})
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
                'model_type': 'volatility_forecasting',
                'version': f"v{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                'training_data_size': len(market_data),
                'features_count': len(features_df.columns),
                'horizons': self.config.prediction_horizons,
                'performance': results['performance'],
                'volatility_thresholds': results['volatility_thresholds']
            }
            
            await self.model_manager.save_model_metadata(
                f"volatility_forecasting_{symbol}", model_metadata
            )
            
            logger.info(f"Successfully trained volatility forecasting model for {symbol}")
            return results
            
        except Exception as e:
            logger.error(f"Error training volatility forecasting model: {e}")
            raise
    
    async def forecast_volatility(self, 
                                 symbol: str, 
                                 current_data: pd.DataFrame,
                                 use_cache: bool = True) -> VolatilityForecast:
        """
        Generate volatility forecasts for all configured horizons.
        
        Args:
            symbol: Trading symbol
            current_data: Recent market data for feature generation
            use_cache: Whether to use cached forecasts
            
        Returns:
            Volatility forecast with confidence scores
        """
        try:
            # Check cache first
            cache_key = f"{symbol}_{current_data.index[-1]}"
            if use_cache and cache_key in self.forecast_cache:
                cached_forecast = self.forecast_cache[cache_key]
                if cached_forecast.expires_at > datetime.utcnow():
                    return cached_forecast
            
            # Calculate volatility features
            volatility_data = await self._calculate_volatility_features(current_data)
            
            # Prepare features
            features_df = await self._prepare_volatility_features(volatility_data)
            latest_features = features_df.iloc[-1:].values
            
            # Scale features
            if symbol in self.scalers:
                latest_features = self.scalers[symbol].transform(latest_features)
            
            current_volatility = float(volatility_data['realized_vol_20'].iloc[-1])
            forecasts = {}
            confidence_scores = {}
            
            # Generate forecasts for each horizon
            for horizon in self.config.prediction_horizons:
                if symbol not in self.models or horizon not in self.models[symbol]:
                    logger.warning(f"No trained model for {symbol} horizon {horizon}")
                    continue
                
                horizon_forecast, confidence = await self._forecast_horizon(
                    symbol, latest_features, horizon
                )
                
                forecasts[horizon] = horizon_forecast
                confidence_scores[horizon] = confidence
            
            # Analyze volatility regime and trend
            regime = self._determine_volatility_regime(symbol, current_volatility)
            trend = self._analyze_volatility_trend(forecasts, current_volatility)
            risk_level = self._calculate_risk_level(symbol, current_volatility, forecasts)
            
            # Create forecast result
            forecast = VolatilityForecast(
                symbol=symbol,
                current_volatility=current_volatility,
                forecasts=forecasts,
                confidence_scores=confidence_scores,
                volatility_regime=regime,
                trend=trend,
                risk_level=risk_level,
                features_used=list(features_df.columns),
                model_version=f"ensemble_{len(self.config.ensemble_models)}",
                forecast_time=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(
                    minutes=self.config.max_prediction_age_minutes
                )
            )
            
            # Cache forecast
            self.forecast_cache[cache_key] = forecast
            
            return forecast
            
        except Exception as e:
            logger.error(f"Error generating volatility forecast: {e}")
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
            logger.info(f"Evaluating volatility forecasting model for {symbol}")
            
            # Calculate volatility features
            volatility_data = await self._calculate_volatility_features(test_data)
            
            # Prepare test features and targets
            features_df = await self._prepare_volatility_features(volatility_data)
            targets_dict = self._prepare_volatility_targets(volatility_data)
            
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
    
    async def get_volatility_regime_analysis(self, symbol: str) -> Dict[str, Any]:
        """Get volatility regime analysis for a symbol."""
        thresholds = self.volatility_thresholds.get(symbol, {})
        return {
            'symbol': symbol,
            'thresholds': thresholds,
            'regime_definitions': {
                'low': f"< {thresholds.get('low', 0.1):.4f}",
                'medium': f"{thresholds.get('low', 0.1):.4f} - {thresholds.get('medium', 0.2):.4f}",
                'high': f"{thresholds.get('medium', 0.2):.4f} - {thresholds.get('high', 0.4):.4f}",
                'extreme': f"> {thresholds.get('high', 0.4):.4f}"
            }
        }
    
    # Private methods
    
    async def _calculate_volatility_features(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Calculate various volatility estimators and features."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self._compute_volatility_features,
            market_data
        )
    
    def _compute_volatility_features(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Compute volatility features synchronously."""
        df = market_data.copy()
        
        # Calculate returns
        df['returns'] = df['close'].pct_change()
        df['log_returns'] = np.log(df['close'] / df['close'].shift(1))
        
        # Realized volatility for different windows
        for window in self.config.volatility_windows:
            df[f'realized_vol_{window}'] = df['returns'].rolling(window).std() * np.sqrt(252)
            df[f'log_realized_vol_{window}'] = df['log_returns'].rolling(window).std() * np.sqrt(252)
        
        # EWMA volatility
        alpha = self.config.ewma_alpha
        df['ewma_vol'] = df['returns'].ewm(alpha=alpha).std() * np.sqrt(252)
        
        # High-Low volatility estimators
        df['hl_vol'] = np.log(df['high'] / df['low'])
        df['parkinson_vol'] = np.sqrt(252) * np.sqrt(0.25 * np.log(df['high'] / df['low'])**2)
        
        # Garman-Klass volatility
        df['gk_vol'] = np.sqrt(252) * np.sqrt(
            0.5 * (np.log(df['high'] / df['low']))**2 - 
            (2 * np.log(2) - 1) * (np.log(df['close'] / df['open']))**2
        )
        
        # Volume-based volatility features
        df['volume_vol'] = df['volume'].rolling(20).std()
        df['price_volume_corr'] = df['returns'].rolling(20).corr(df['volume'].pct_change())
        
        # Volatility clustering features
        df['vol_autocorr'] = df['realized_vol_20'].rolling(50).apply(
            lambda x: x.autocorr(lag=1) if len(x) > 1 else 0
        )
        
        # Volatility regime indicators
        df['vol_percentile'] = df['realized_vol_20'].rolling(100).rank(pct=True)
        df['vol_zscore'] = (df['realized_vol_20'] - df['realized_vol_20'].rolling(100).mean()) / df['realized_vol_20'].rolling(100).std()
        
        return df.dropna()
    
    async def _prepare_volatility_features(self, volatility_data: pd.DataFrame) -> pd.DataFrame:
        """Prepare features for volatility modeling."""
        feature_columns = []
        
        # Volatility features
        for window in self.config.volatility_windows:
            feature_columns.extend([
                f'realized_vol_{window}',
                f'log_realized_vol_{window}'
            ])
        
        feature_columns.extend([
            'ewma_vol', 'hl_vol', 'parkinson_vol', 'gk_vol',
            'volume_vol', 'price_volume_corr', 'vol_autocorr',
            'vol_percentile', 'vol_zscore'
        ])
        
        # Lagged volatility features
        for lag in [1, 2, 3, 5, 10]:
            feature_columns.append(f'realized_vol_20_lag_{lag}')
            volatility_data[f'realized_vol_20_lag_{lag}'] = volatility_data['realized_vol_20'].shift(lag)
        
        # Moving averages of volatility
        for window in [5, 10, 20]:
            feature_columns.append(f'vol_ma_{window}')
            volatility_data[f'vol_ma_{window}'] = volatility_data['realized_vol_20'].rolling(window).mean()
        
        # Volatility momentum
        feature_columns.append('vol_momentum')
        volatility_data['vol_momentum'] = (
            volatility_data['realized_vol_20'] / volatility_data['realized_vol_20'].shift(5) - 1
        )
        
        return volatility_data[feature_columns].dropna()
    
    def _prepare_volatility_targets(self, volatility_data: pd.DataFrame) -> Dict[int, pd.Series]:
        """Prepare target variables for different forecast horizons."""
        targets = {}
        
        for horizon in self.config.prediction_horizons:
            # Future realized volatility at horizon
            future_vol = volatility_data['realized_vol_20'].shift(-horizon)
            targets[horizon] = future_vol.dropna()
        
        return targets
    
    def _calibrate_volatility_thresholds(self, symbol: str, volatility_data: pd.DataFrame):
        """Calibrate volatility regime thresholds based on historical data."""
        vol_series = volatility_data['realized_vol_20'].dropna()
        
        # Use percentiles to define regimes
        thresholds = {
            'low': vol_series.quantile(0.25),
            'medium': vol_series.quantile(0.50),
            'high': vol_series.quantile(0.75),
            'extreme': vol_series.quantile(0.90)
        }
        
        self.volatility_thresholds[symbol] = thresholds
        logger.info(f"Calibrated volatility thresholds for {symbol}: {thresholds}")
    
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
        
        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        self.scalers[symbol] = scaler
        
        # Split data
        split_idx = int(len(X_scaled) * self.config.train_test_split)
        X_train, X_test = X_scaled[:split_idx], X_scaled[split_idx:]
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
            model = self._create_volatility_model(model_name)
            
            # Train model
            model.fit(X_train, y_train)
            
            # Evaluate
            y_pred = model.predict(X_test)
            performance = {
                'mse': mean_squared_error(y_test, y_pred),
                'mae': mean_absolute_error(y_test, y_pred),
                'r2': r2_score(y_test, y_pred)
            }
            
            # Feature importance (for tree-based models)
            if hasattr(model, 'feature_importances_'):
                importance = dict(zip(features_df.columns, model.feature_importances_))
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
    
    def _create_volatility_model(self, model_name: str):
        """Create a volatility model instance based on name."""
        models = {
            'rf': RandomForestRegressor(
                n_estimators=100, 
                max_depth=8, 
                random_state=42,
                n_jobs=-1
            ),
            'gb': GradientBoostingRegressor(
                n_estimators=100, 
                max_depth=4, 
                learning_rate=0.1,
                random_state=42
            ),
            'ridge': Ridge(alpha=1.0)
        }
        
        return models.get(model_name, RandomForestRegressor())
    
    async def _forecast_horizon(self, 
                               symbol: str, 
                               features: np.ndarray, 
                               horizon: int) -> Tuple[float, float]:
        """Generate ensemble forecast for a specific horizon."""
        
        if symbol not in self.models or horizon not in self.models[symbol]:
            raise ValueError(f"No trained models for {symbol} horizon {horizon}")
        
        forecasts = []
        weights = []
        
        # Get forecasts from all models
        for model_name, model in self.models[symbol][horizon].items():
            forecast = model.predict(features)[0]
            forecasts.append(forecast)
            
            # Weight by model performance (inverse of MSE)
            performance = self.performance_metrics[symbol][horizon][model_name]
            weight = 1.0 / (1.0 + performance['mse'])
            weights.append(weight)
        
        # Weighted ensemble forecast
        weights = np.array(weights)
        weights = weights / weights.sum()
        
        ensemble_forecast = np.average(forecasts, weights=weights)
        
        # Calculate confidence based on forecast variance
        forecast_variance = np.var(forecasts)
        confidence = max(0.0, min(1.0, 1.0 - forecast_variance / np.mean(forecasts)**2))
        
        return float(ensemble_forecast), float(confidence)
    
    def _determine_volatility_regime(self, symbol: str, current_volatility: float) -> str:
        """Determine current volatility regime."""
        thresholds = self.volatility_thresholds.get(symbol, {})
        
        if current_volatility < thresholds.get('low', 0.1):
            return 'low'
        elif current_volatility < thresholds.get('medium', 0.2):
            return 'medium'
        elif current_volatility < thresholds.get('high', 0.4):
            return 'high'
        else:
            return 'extreme'
    
    def _analyze_volatility_trend(self, 
                                 forecasts: Dict[int, float], 
                                 current_volatility: float) -> str:
        """Analyze volatility trend from forecasts."""
        if not forecasts:
            return 'stable'
        
        # Calculate average forecast change
        changes = []
        for horizon, forecast in forecasts.items():
            change = (forecast - current_volatility) / current_volatility
            changes.append(change)
        
        avg_change = np.mean(changes)
        
        if avg_change > 0.05:  # 5% increase
            return 'increasing'
        elif avg_change < -0.05:  # 5% decrease
            return 'decreasing'
        else:
            return 'stable'
    
    def _calculate_risk_level(self, 
                             symbol: str, 
                             current_volatility: float,
                             forecasts: Dict[int, float]) -> float:
        """Calculate overall risk level based on volatility."""
        thresholds = self.volatility_thresholds.get(symbol, {})
        
        # Base risk from current volatility
        max_threshold = thresholds.get('extreme', 0.4)
        base_risk = min(1.0, current_volatility / max_threshold)
        
        # Adjust for forecast trend
        if forecasts:
            avg_forecast = np.mean(list(forecasts.values()))
            forecast_risk = min(1.0, avg_forecast / max_threshold)
            
            # Weighted combination
            risk_level = 0.6 * base_risk + 0.4 * forecast_risk
        else:
            risk_level = base_risk
        
        return float(risk_level)
    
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
        
        # Scale features
        if symbol in self.scalers:
            X_scaled = self.scalers[symbol].transform(X)
        else:
            X_scaled = X.values
        
        evaluation = {
            'horizon': horizon,
            'test_samples': len(X),
            'models': {}
        }
        
        # Evaluate each model
        for model_name, model in self.models[symbol][horizon].items():
            y_pred = model.predict(X_scaled)
            
            model_eval = {
                'mse': mean_squared_error(y, y_pred),
                'mae': mean_absolute_error(y, y_pred),
                'r2': r2_score(y, y_pred),
                'volatility_accuracy': self._calculate_volatility_accuracy(
                    symbol, y.values, y_pred
                )
            }
            
            evaluation['models'][model_name] = model_eval
        
        return evaluation
    
    def _calculate_volatility_accuracy(self, 
                                     symbol: str,
                                     actual: np.ndarray, 
                                     predicted: np.ndarray) -> float:
        """Calculate volatility regime prediction accuracy."""
        try:
            thresholds = self.volatility_thresholds.get(symbol, {})
            
            def get_regime(vol):
                if vol < thresholds.get('low', 0.1):
                    return 0
                elif vol < thresholds.get('medium', 0.2):
                    return 1
                elif vol < thresholds.get('high', 0.4):
                    return 2
                else:
                    return 3
            
            actual_regimes = [get_regime(vol) for vol in actual]
            predicted_regimes = [get_regime(vol) for vol in predicted]
            
            correct = sum(a == p for a, p in zip(actual_regimes, predicted_regimes))
            total = len(actual_regimes)
            
            return correct / total if total > 0 else 0.0
            
        except Exception:
            return 0.0
    
    def __del__(self):
        """Cleanup resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)
