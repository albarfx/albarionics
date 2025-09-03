"""
Market Regime Detection Model

Advanced machine learning model for detecting and classifying market regimes
using Hidden Markov Models, clustering, and ensemble classification methods.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import cross_val_score
import asyncio
from concurrent.futures import ThreadPoolExecutor

from ..infrastructure.model_manager import ModelManager
from ..infrastructure.feature_engine import FeatureEngine
from ..infrastructure.inference_engine import InferenceEngine

logger = logging.getLogger(__name__)

@dataclass
class MarketRegimeConfig:
    """Configuration for market regime detection model"""
    lookback_periods: int = 100
    regime_types: List[str] = None  # ['trending_up', 'trending_down', 'sideways', 'volatile']
    feature_sets: List[str] = None  # ['technical', 'volatility', 'momentum', 'statistical']
    classification_models: List[str] = None  # ['rf', 'gb', 'gmm']
    n_regimes: int = 4
    regime_stability_periods: int = 10
    train_test_split: float = 0.8
    cross_validation_folds: int = 5
    retrain_frequency_hours: int = 6
    confidence_threshold: float = 0.7
    max_prediction_age_minutes: int = 15
    volatility_threshold: float = 0.02
    trend_threshold: float = 0.01
    
    def __post_init__(self):
        if self.regime_types is None:
            self.regime_types = ['trending_up', 'trending_down', 'sideways', 'volatile']
        if self.feature_sets is None:
            self.feature_sets = ['technical', 'volatility', 'momentum', 'statistical']
        if self.classification_models is None:
            self.classification_models = ['rf', 'gb', 'gmm']

@dataclass
class MarketRegimeDetection:
    """Market regime detection result"""
    symbol: str
    current_regime: str
    regime_probability: float
    regime_confidence: float
    regime_duration: int  # periods in current regime
    regime_stability: float  # 0.0 to 1.0
    transition_probability: Dict[str, float]  # regime -> probability
    regime_characteristics: Dict[str, float]
    features_used: List[str]
    model_version: str
    detection_time: datetime
    expires_at: datetime

class MarketRegimeModel:
    """
    Advanced market regime detection model using ensemble classification
    and unsupervised learning methods.
    """
    
    def __init__(self, config: Optional[MarketRegimeConfig] = None):
        self.config = config or MarketRegimeConfig()
        self.model_manager = ModelManager()
        self.feature_engine = FeatureEngine()
        self.inference_engine = InferenceEngine(
            model_manager=self.model_manager,
            feature_engine=self.feature_engine
        )
        
        # Model components
        self.models: Dict[str, Any] = {}  # symbol -> model
        self.scalers: Dict[str, StandardScaler] = {}  # symbol -> scaler
        self.regime_encoders: Dict[str, Dict[str, int]] = {}  # symbol -> regime_mapping
        self.regime_decoders: Dict[str, Dict[int, str]] = {}  # symbol -> reverse_mapping
        
        # Regime characteristics and thresholds
        self.regime_characteristics: Dict[str, Dict[str, Dict[str, float]]] = {}
        self.regime_transition_matrix: Dict[str, np.ndarray] = {}
        
        # Detection cache
        self.detection_cache: Dict[str, MarketRegimeDetection] = {}
        
        # Thread pool for CPU-intensive operations
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        logger.info(f"Initialized MarketRegimeModel with config: {self.config}")
    
    async def train_model(self, 
                         symbol: str, 
                         market_data: pd.DataFrame,
                         retrain: bool = False) -> Dict[str, Any]:
        """
        Train market regime detection models.
        
        Args:
            symbol: Trading symbol
            market_data: Historical market data with OHLCV
            retrain: Whether to retrain existing models
            
        Returns:
            Training results and performance metrics
        """
        try:
            logger.info(f"Training market regime detection model for {symbol}")
            
            # Prepare regime features
            features_df = await self._prepare_regime_features(market_data)
            
            # Detect regimes using unsupervised learning
            regime_labels = await self._detect_regimes_unsupervised(features_df)
            
            # Create regime mappings
            self._create_regime_mappings(symbol, regime_labels)
            
            # Calculate regime characteristics
            self._calculate_regime_characteristics(symbol, features_df, regime_labels)
            
            # Calculate transition matrix
            self._calculate_transition_matrix(symbol, regime_labels)
            
            # Train supervised models
            training_results = await self._train_supervised_models(
                symbol, features_df, regime_labels
            )
            
            results = {
                'symbol': symbol,
                'training_time': datetime.utcnow(),
                'n_regimes_detected': len(np.unique(regime_labels)),
                'regime_distribution': dict(zip(*np.unique(regime_labels, return_counts=True))),
                'model_performance': training_results['performance'],
                'regime_characteristics': self.regime_characteristics.get(symbol, {}),
                'transition_matrix': self.regime_transition_matrix.get(symbol, np.array([])).tolist()
            }
            
            # Save model metadata
            model_metadata = {
                'symbol': symbol,
                'model_type': 'market_regime',
                'version': f"v{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                'training_data_size': len(market_data),
                'features_count': len(features_df.columns),
                'n_regimes': len(np.unique(regime_labels)),
                'performance': training_results['performance']
            }
            
            await self.model_manager.save_model_metadata(
                f"market_regime_{symbol}", model_metadata
            )
            
            logger.info(f"Successfully trained market regime detection model for {symbol}")
            return results
            
        except Exception as e:
            logger.error(f"Error training market regime detection model: {e}")
            raise
    
    async def detect_regime(self, 
                           symbol: str, 
                           current_data: pd.DataFrame,
                           use_cache: bool = True) -> MarketRegimeDetection:
        """
        Detect current market regime.
        
        Args:
            symbol: Trading symbol
            current_data: Recent market data for feature generation
            use_cache: Whether to use cached detections
            
        Returns:
            Market regime detection with confidence scores
        """
        try:
            # Check cache first
            cache_key = f"{symbol}_{current_data.index[-1]}"
            if use_cache and cache_key in self.detection_cache:
                cached_detection = self.detection_cache[cache_key]
                if cached_detection.expires_at > datetime.utcnow():
                    return cached_detection
            
            # Prepare features
            features_df = await self._prepare_regime_features(current_data)
            latest_features = features_df.iloc[-1:].values
            
            # Scale features
            if symbol in self.scalers:
                latest_features = self.scalers[symbol].transform(latest_features)
            
            # Detect regime using ensemble
            regime_pred, confidence = await self._detect_regime_ensemble(
                symbol, latest_features
            )
            
            # Get regime name
            regime_decoder = self.regime_decoders.get(symbol, {})
            current_regime = regime_decoder.get(regime_pred, 'unknown')
            
            # Calculate regime duration and stability
            regime_duration = self._calculate_regime_duration(
                symbol, features_df, regime_pred
            )
            
            regime_stability = self._calculate_regime_stability(
                symbol, features_df, regime_pred
            )
            
            # Calculate transition probabilities
            transition_probs = self._calculate_transition_probabilities(
                symbol, regime_pred
            )
            
            # Get regime characteristics
            regime_chars = self.regime_characteristics.get(symbol, {}).get(
                current_regime, {}
            )
            
            # Create detection result
            detection = MarketRegimeDetection(
                symbol=symbol,
                current_regime=current_regime,
                regime_probability=float(confidence),
                regime_confidence=float(confidence),
                regime_duration=regime_duration,
                regime_stability=regime_stability,
                transition_probability=transition_probs,
                regime_characteristics=regime_chars,
                features_used=list(features_df.columns),
                model_version=f"ensemble_{len(self.config.classification_models)}",
                detection_time=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(
                    minutes=self.config.max_prediction_age_minutes
                )
            )
            
            # Cache detection
            self.detection_cache[cache_key] = detection
            
            return detection
            
        except Exception as e:
            logger.error(f"Error detecting market regime: {e}")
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
            logger.info(f"Evaluating market regime detection model for {symbol}")
            
            # Prepare test features
            features_df = await self._prepare_regime_features(test_data)
            
            # Detect regimes for test data
            test_regime_labels = await self._detect_regimes_unsupervised(features_df)
            
            # Scale features
            if symbol in self.scalers:
                features_scaled = self.scalers[symbol].transform(features_df)
            else:
                features_scaled = features_df.values
            
            evaluation_results = {
                'symbol': symbol,
                'evaluation_time': datetime.utcnow(),
                'test_data_size': len(test_data),
                'models': {}
            }
            
            # Evaluate each model
            for model_name, model in self.models[symbol].items():
                if model_name == 'gmm':
                    # For GMM, use predict method
                    y_pred = model.predict(features_scaled)
                else:
                    # For supervised models
                    y_pred = model.predict(features_scaled)
                
                model_eval = {
                    'accuracy': accuracy_score(test_regime_labels, y_pred),
                    'regime_stability': self._evaluate_regime_stability(
                        test_regime_labels, y_pred
                    )
                }
                
                evaluation_results['models'][model_name] = model_eval
            
            return evaluation_results
            
        except Exception as e:
            logger.error(f"Error evaluating model: {e}")
            raise
    
    async def get_regime_analysis(self, symbol: str) -> Dict[str, Any]:
        """Get comprehensive regime analysis for a symbol."""
        return {
            'symbol': symbol,
            'regime_characteristics': self.regime_characteristics.get(symbol, {}),
            'transition_matrix': self.regime_transition_matrix.get(symbol, np.array([])).tolist(),
            'regime_mappings': self.regime_decoders.get(symbol, {})
        }
    
    # Private methods
    
    async def _prepare_regime_features(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Prepare features for regime detection."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self._compute_regime_features,
            market_data
        )
    
    def _compute_regime_features(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Compute regime detection features synchronously."""
        df = market_data.copy()
        
        # Price-based features
        df['returns'] = df['close'].pct_change()
        df['log_returns'] = np.log(df['close'] / df['close'].shift(1))
        
        # Trend features
        for window in [5, 10, 20, 50]:
            df[f'sma_{window}'] = df['close'].rolling(window).mean()
            df[f'trend_{window}'] = (df['close'] - df[f'sma_{window}']) / df[f'sma_{window}']
            df[f'slope_{window}'] = df['close'].rolling(window).apply(
                lambda x: np.polyfit(range(len(x)), x, 1)[0] if len(x) == window else 0
            )
        
        # Volatility features
        for window in [5, 10, 20]:
            df[f'volatility_{window}'] = df['returns'].rolling(window).std()
            df[f'volatility_ratio_{window}'] = df[f'volatility_{window}'] / df['volatility_20']
        
        # Momentum features
        for period in [5, 10, 20]:
            df[f'momentum_{period}'] = df['close'] / df['close'].shift(period) - 1
            df[f'roc_{period}'] = df['close'].pct_change(period)
        
        # Volume features
        df['volume_sma'] = df['volume'].rolling(20).mean()
        df['volume_ratio'] = df['volume'] / df['volume_sma']
        df['price_volume_trend'] = ((df['close'] - df['close'].shift(1)) / df['close'].shift(1)) * df['volume']
        
        # Range features
        df['true_range'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                abs(df['high'] - df['close'].shift(1)),
                abs(df['low'] - df['close'].shift(1))
            )
        )
        df['atr'] = df['true_range'].rolling(14).mean()
        df['range_ratio'] = df['true_range'] / df['atr']
        
        # Statistical features
        for window in [10, 20]:
            df[f'skewness_{window}'] = df['returns'].rolling(window).skew()
            df[f'kurtosis_{window}'] = df['returns'].rolling(window).kurt()
            df[f'autocorr_{window}'] = df['returns'].rolling(window).apply(
                lambda x: x.autocorr(lag=1) if len(x) > 1 else 0
            )
        
        # Market microstructure features
        df['bid_ask_spread'] = (df['high'] - df['low']) / df['close']
        df['price_impact'] = abs(df['returns']) / (df['volume'] / df['volume'].rolling(20).mean())
        
        # Regime-specific features
        df['trend_strength'] = abs(df['slope_20'])
        df['volatility_regime'] = pd.qcut(df['volatility_20'], q=3, labels=[0, 1, 2])
        df['momentum_regime'] = pd.qcut(df['momentum_10'], q=3, labels=[0, 1, 2])
        
        # Select relevant features
        feature_columns = [col for col in df.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
        
        return df[feature_columns].dropna()
    
    async def _detect_regimes_unsupervised(self, features_df: pd.DataFrame) -> np.ndarray:
        """Detect regimes using unsupervised learning."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self._compute_regimes_unsupervised,
            features_df
        )
    
    def _compute_regimes_unsupervised(self, features_df: pd.DataFrame) -> np.ndarray:
        """Compute regimes using clustering methods."""
        # Scale features
        scaler = StandardScaler()
        features_scaled = scaler.fit_transform(features_df)
        
        # Use Gaussian Mixture Model for regime detection
        gmm = GaussianMixture(
            n_components=self.config.n_regimes,
            covariance_type='full',
            random_state=42
        )
        
        regime_labels = gmm.fit_predict(features_scaled)
        
        # Post-process labels to ensure stability
        regime_labels = self._smooth_regime_labels(regime_labels)
        
        return regime_labels
    
    def _smooth_regime_labels(self, labels: np.ndarray) -> np.ndarray:
        """Smooth regime labels to reduce noise."""
        smoothed = labels.copy()
        window = self.config.regime_stability_periods
        
        for i in range(window, len(labels) - window):
            # Get window around current point
            window_labels = labels[i-window:i+window+1]
            
            # Find most common label in window
            unique, counts = np.unique(window_labels, return_counts=True)
            most_common = unique[np.argmax(counts)]
            
            # Only change if there's strong evidence
            if counts[np.argmax(counts)] > len(window_labels) * 0.6:
                smoothed[i] = most_common
        
        return smoothed
    
    def _create_regime_mappings(self, symbol: str, regime_labels: np.ndarray):
        """Create mappings between regime labels and names."""
        unique_labels = np.unique(regime_labels)
        
        # Create simple numeric mapping for now
        # In practice, you might want to analyze regime characteristics
        # to assign meaningful names
        regime_encoder = {}
        regime_decoder = {}
        
        for i, label in enumerate(unique_labels):
            regime_name = f"regime_{label}"
            regime_encoder[regime_name] = label
            regime_decoder[label] = regime_name
        
        self.regime_encoders[symbol] = regime_encoder
        self.regime_decoders[symbol] = regime_decoder
    
    def _calculate_regime_characteristics(self, 
                                        symbol: str, 
                                        features_df: pd.DataFrame, 
                                        regime_labels: np.ndarray):
        """Calculate characteristics for each regime."""
        characteristics = {}
        
        for regime_label in np.unique(regime_labels):
            regime_mask = regime_labels == regime_label
            regime_features = features_df[regime_mask]
            
            regime_name = self.regime_decoders[symbol][regime_label]
            
            # Calculate key statistics
            characteristics[regime_name] = {
                'mean_volatility': float(regime_features.filter(like='volatility').mean().mean()),
                'mean_trend': float(regime_features.filter(like='trend').mean().mean()),
                'mean_momentum': float(regime_features.filter(like='momentum').mean().mean()),
                'duration_periods': int(regime_mask.sum()),
                'frequency': float(regime_mask.sum() / len(regime_labels))
            }
        
        self.regime_characteristics[symbol] = characteristics
    
    def _calculate_transition_matrix(self, symbol: str, regime_labels: np.ndarray):
        """Calculate regime transition matrix."""
        unique_labels = np.unique(regime_labels)
        n_regimes = len(unique_labels)
        
        # Initialize transition matrix
        transition_matrix = np.zeros((n_regimes, n_regimes))
        
        # Count transitions
        for i in range(len(regime_labels) - 1):
            current_regime = np.where(unique_labels == regime_labels[i])[0][0]
            next_regime = np.where(unique_labels == regime_labels[i + 1])[0][0]
            transition_matrix[current_regime, next_regime] += 1
        
        # Normalize to probabilities
        row_sums = transition_matrix.sum(axis=1)
        transition_matrix = transition_matrix / row_sums[:, np.newaxis]
        
        # Handle division by zero
        transition_matrix = np.nan_to_num(transition_matrix)
        
        self.regime_transition_matrix[symbol] = transition_matrix
    
    async def _train_supervised_models(self, 
                                      symbol: str, 
                                      features_df: pd.DataFrame,
                                      regime_labels: np.ndarray) -> Dict[str, Any]:
        """Train supervised models for regime classification."""
        
        # Scale features
        scaler = StandardScaler()
        features_scaled = scaler.fit_transform(features_df)
        self.scalers[symbol] = scaler
        
        # Split data
        split_idx = int(len(features_scaled) * self.config.train_test_split)
        X_train, X_test = features_scaled[:split_idx], features_scaled[split_idx:]
        y_train, y_test = regime_labels[:split_idx], regime_labels[split_idx:]
        
        # Initialize model storage
        self.models[symbol] = {}
        
        # Train models
        models_performance = {}
        
        for model_name in self.config.classification_models:
            model = self._create_regime_model(model_name)
            
            # Train model
            model.fit(X_train, y_train)
            
            # Evaluate
            y_pred = model.predict(X_test)
            performance = {
                'accuracy': accuracy_score(y_test, y_pred),
                'cv_accuracy': cross_val_score(
                    model, X_train, y_train, 
                    cv=self.config.cross_validation_folds
                ).mean()
            }
            
            # Store model and performance
            self.models[symbol][model_name] = model
            models_performance[model_name] = performance
        
        return {'performance': models_performance}
    
    def _create_regime_model(self, model_name: str):
        """Create a regime detection model instance based on name."""
        models = {
            'rf': RandomForestClassifier(
                n_estimators=100, 
                max_depth=10, 
                random_state=42,
                n_jobs=-1
            ),
            'gb': GradientBoostingClassifier(
                n_estimators=100, 
                max_depth=6, 
                random_state=42
            ),
            'gmm': GaussianMixture(
                n_components=self.config.n_regimes,
                covariance_type='full',
                random_state=42
            )
        }
        
        return models.get(model_name, RandomForestClassifier())
    
    async def _detect_regime_ensemble(self, 
                                     symbol: str, 
                                     features: np.ndarray) -> Tuple[int, float]:
        """Detect regime using ensemble of models."""
        
        if symbol not in self.models:
            raise ValueError(f"No trained models for {symbol}")
        
        predictions = []
        confidences = []
        
        # Get predictions from all models
        for model_name, model in self.models[symbol].items():
            if model_name == 'gmm':
                pred = model.predict(features)[0]
                # For GMM, use prediction probability as confidence
                proba = model.predict_proba(features)[0]
                confidence = np.max(proba)
            else:
                pred = model.predict(features)[0]
                # For supervised models, use prediction probability
                if hasattr(model, 'predict_proba'):
                    proba = model.predict_proba(features)[0]
                    confidence = np.max(proba)
                else:
                    confidence = 0.5  # Default confidence
            
            predictions.append(pred)
            confidences.append(confidence)
        
        # Ensemble prediction (majority vote)
        unique_preds, counts = np.unique(predictions, return_counts=True)
        ensemble_pred = unique_preds[np.argmax(counts)]
        
        # Ensemble confidence (average of matching predictions)
        matching_confidences = [conf for pred, conf in zip(predictions, confidences) 
                               if pred == ensemble_pred]
        ensemble_confidence = np.mean(matching_confidences)
        
        return int(ensemble_pred), float(ensemble_confidence)
    
    def _calculate_regime_duration(self, 
                                  symbol: str, 
                                  features_df: pd.DataFrame, 
                                  current_regime: int) -> int:
        """Calculate how long the current regime has been active."""
        # This is a simplified version - in practice, you'd track regime history
        return 1
    
    def _calculate_regime_stability(self, 
                                   symbol: str, 
                                   features_df: pd.DataFrame, 
                                   current_regime: int) -> float:
        """Calculate stability of the current regime."""
        # This is a simplified version - in practice, you'd analyze recent predictions
        return 0.8
    
    def _calculate_transition_probabilities(self, 
                                          symbol: str, 
                                          current_regime: int) -> Dict[str, float]:
        """Calculate probabilities of transitioning to other regimes."""
        if symbol not in self.regime_transition_matrix:
            return {}
        
        transition_matrix = self.regime_transition_matrix[symbol]
        regime_decoder = self.regime_decoders.get(symbol, {})
        
        # Find current regime index
        unique_labels = list(regime_decoder.keys())
        if current_regime not in unique_labels:
            return {}
        
        regime_idx = unique_labels.index(current_regime)
        
        # Get transition probabilities
        transition_probs = {}
        for i, prob in enumerate(transition_matrix[regime_idx]):
            target_regime = regime_decoder.get(unique_labels[i], f'regime_{i}')
            transition_probs[target_regime] = float(prob)
        
        return transition_probs
    
    def _evaluate_regime_stability(self, 
                                  actual: np.ndarray, 
                                  predicted: np.ndarray) -> float:
        """Evaluate regime stability (how often regimes change)."""
        actual_changes = np.sum(actual[1:] != actual[:-1])
        predicted_changes = np.sum(predicted[1:] != predicted[:-1])
        
        # Stability score based on similar change frequency
        if actual_changes == 0:
            return 1.0 if predicted_changes == 0 else 0.0
        
        stability = 1.0 - abs(actual_changes - predicted_changes) / len(actual)
        return max(0.0, stability)
    
    def __del__(self):
        """Cleanup resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=False)
