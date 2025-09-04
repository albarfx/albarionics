"""
Model Manager

This module provides comprehensive model lifecycle management including
training, versioning, deployment, and monitoring of ML models.
"""

import asyncio
import logging
import pickle
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Tuple
from uuid import uuid4
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib

from app.core.exceptions import MLException
from app.core.config import settings

logger = logging.getLogger(__name__)


class ModelMetadata:
    """Model metadata container"""
    
    def __init__(
        self,
        model_id: str,
        model_type: str,
        version: str,
        created_at: datetime,
        features: List[str],
        target: str,
        performance_metrics: Dict[str, float],
        hyperparameters: Dict[str, Any],
        training_data_info: Dict[str, Any]
    ):
        self.model_id = model_id
        self.model_type = model_type
        self.version = version
        self.created_at = created_at
        self.features = features
        self.target = target
        self.performance_metrics = performance_metrics
        self.hyperparameters = hyperparameters
        self.training_data_info = training_data_info
        self.last_used = None
        self.usage_count = 0
        self.is_active = True


class ModelManager:
    """
    Comprehensive ML Model Management System
    
    Handles model training, versioning, deployment, and monitoring
    with support for A/B testing and performance tracking.
    """
    
    def __init__(self, models_directory: Optional[str] = None):
        self.models_directory = Path(models_directory or "/tmp/models")
        self.models_directory.mkdir(exist_ok=True, parents=True)
        
        # Model registry
        self.model_registry: Dict[str, ModelMetadata] = {}
        self.active_models: Dict[str, str] = {}  # model_type -> model_id
        
        # Performance tracking
        self.performance_history: Dict[str, List[Dict]] = {}
        self.prediction_cache: Dict[str, Dict] = {}
        
        # A/B testing
        self.ab_tests: Dict[str, Dict] = {}
        
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        
        # Flag to track if models have been loaded
        self._models_loaded = False
    
    async def _ensure_models_loaded(self) -> None:
        """Ensure models are loaded from disk"""
        if not self._models_loaded:
            await self._load_existing_models()
            self._models_loaded = True
    
    async def _load_existing_models(self) -> None:
        """Load existing models from disk"""
        try:
            metadata_file = self.models_directory / "registry.json"
            if metadata_file.exists():
                with open(metadata_file, 'r') as f:
                    registry_data = json.load(f)
                
                for model_id, data in registry_data.items():
                    metadata = ModelMetadata(
                        model_id=data['model_id'],
                        model_type=data['model_type'],
                        version=data['version'],
                        created_at=datetime.fromisoformat(data['created_at']),
                        features=data['features'],
                        target=data['target'],
                        performance_metrics=data['performance_metrics'],
                        hyperparameters=data['hyperparameters'],
                        training_data_info=data['training_data_info']
                    )
                    self.model_registry[model_id] = metadata
                
                self.logger.info(f"Loaded {len(self.model_registry)} models from registry")
                
        except Exception as e:
            self.logger.error(f"Error loading existing models: {str(e)}")
    
    async def train_model(
        self,
        model_type: str,
        model_class: BaseEstimator,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: Optional[pd.DataFrame] = None,
        y_val: Optional[pd.Series] = None,
        hyperparameters: Optional[Dict[str, Any]] = None,
        model_id: Optional[str] = None
    ) -> str:
        """
        Train a new model
        
        Args:
            model_type: Type of model (e.g., 'price_prediction', 'volatility_forecasting')
            model_class: Sklearn-compatible model class
            X_train: Training features
            y_train: Training target
            X_val: Validation features (optional)
            y_val: Validation target (optional)
            hyperparameters: Model hyperparameters
            model_id: Optional custom model ID
            
        Returns:
            Model ID of the trained model
        """
        try:
            model_id = model_id or f"{model_type}_{uuid4().hex[:8]}"
            hyperparameters = hyperparameters or {}
            
            self.logger.info(f"Training model {model_id} of type {model_type}")
            
            # Initialize and train model
            model = model_class(**hyperparameters)
            model.fit(X_train, y_train)
            
            # Calculate performance metrics
            train_pred = model.predict(X_train)
            performance_metrics = {
                'train_mse': float(mean_squared_error(y_train, train_pred)),
                'train_mae': float(mean_absolute_error(y_train, train_pred)),
                'train_r2': float(r2_score(y_train, train_pred))
            }
            
            if X_val is not None and y_val is not None:
                val_pred = model.predict(X_val)
                performance_metrics.update({
                    'val_mse': float(mean_squared_error(y_val, val_pred)),
                    'val_mae': float(mean_absolute_error(y_val, val_pred)),
                    'val_r2': float(r2_score(y_val, val_pred))
                })
            
            # Create metadata
            metadata = ModelMetadata(
                model_id=model_id,
                model_type=model_type,
                version="1.0.0",
                created_at=datetime.utcnow(),
                features=list(X_train.columns),
                target=y_train.name or "target",
                performance_metrics=performance_metrics,
                hyperparameters=hyperparameters,
                training_data_info={
                    'train_samples': len(X_train),
                    'val_samples': len(X_val) if X_val is not None else 0,
                    'feature_count': len(X_train.columns),
                    'train_period': {
                        'start': str(X_train.index.min()) if hasattr(X_train.index, 'min') else None,
                        'end': str(X_train.index.max()) if hasattr(X_train.index, 'max') else None
                    }
                }
            )
            
            # Save model and metadata
            await self._save_model(model, metadata)
            
            # Register model
            self.model_registry[model_id] = metadata
            
            # Set as active if it's the first model of this type or performs better
            if await self._should_activate_model(model_id):
                self.active_models[model_type] = model_id
                self.logger.info(f"Activated model {model_id} for type {model_type}")
            
            # Save registry
            await self._save_registry()
            
            self.logger.info(f"Successfully trained model {model_id}")
            return model_id
            
        except Exception as e:
            self.logger.error(f"Error training model: {str(e)}")
            raise MLException(f"Model training failed: {str(e)}")
    
    async def _save_model(self, model: BaseEstimator, metadata: ModelMetadata) -> None:
        """Save model and metadata to disk"""
        try:
            model_dir = self.models_directory / metadata.model_id
            model_dir.mkdir(exist_ok=True)
            
            # Save model
            model_path = model_dir / "model.joblib"
            joblib.dump(model, model_path)
            
            # Save metadata
            metadata_path = model_dir / "metadata.json"
            metadata_dict = {
                'model_id': metadata.model_id,
                'model_type': metadata.model_type,
                'version': metadata.version,
                'created_at': metadata.created_at.isoformat(),
                'features': metadata.features,
                'target': metadata.target,
                'performance_metrics': metadata.performance_metrics,
                'hyperparameters': metadata.hyperparameters,
                'training_data_info': metadata.training_data_info
            }
            
            with open(metadata_path, 'w') as f:
                json.dump(metadata_dict, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Error saving model {metadata.model_id}: {str(e)}")
            raise
    
    async def _should_activate_model(self, model_id: str) -> bool:
        """Determine if a model should be activated"""
        try:
            metadata = self.model_registry[model_id]
            model_type = metadata.model_type
            
            # If no active model of this type, activate
            if model_type not in self.active_models:
                return True
            
            # Compare performance with current active model
            current_active_id = self.active_models[model_type]
            current_metadata = self.model_registry[current_active_id]
            
            # Use validation R2 if available, otherwise training R2
            new_r2 = metadata.performance_metrics.get('val_r2', metadata.performance_metrics.get('train_r2', 0))
            current_r2 = current_metadata.performance_metrics.get('val_r2', current_metadata.performance_metrics.get('train_r2', 0))
            
            return new_r2 > current_r2
            
        except Exception as e:
            self.logger.error(f"Error determining model activation: {str(e)}")
            return False
    
    async def load_model(self, model_id: str) -> BaseEstimator:
        """Load a model from disk"""
        try:
            if model_id not in self.model_registry:
                raise MLException(f"Model {model_id} not found in registry")
            
            model_path = self.models_directory / model_id / "model.joblib"
            if not model_path.exists():
                raise MLException(f"Model file not found: {model_path}")
            
            model = joblib.load(model_path)
            
            # Update usage statistics
            metadata = self.model_registry[model_id]
            metadata.last_used = datetime.utcnow()
            metadata.usage_count += 1
            
            return model
            
        except Exception as e:
            self.logger.error(f"Error loading model {model_id}: {str(e)}")
            raise MLException(f"Failed to load model: {str(e)}")
    
    async def predict(
        self,
        model_type: str,
        features: pd.DataFrame,
        model_id: Optional[str] = None,
        use_cache: bool = True
    ) -> np.ndarray:
        """
        Make predictions using a model
        
        Args:
            model_type: Type of model to use
            features: Input features
            model_id: Specific model ID (uses active model if None)
            use_cache: Whether to use prediction cache
            
        Returns:
            Predictions array
        """
        try:
            # Ensure models are loaded
            await self._ensure_models_loaded()
            
            # Determine model to use
            if model_id is None:
                if model_type not in self.active_models:
                    raise MLException(f"No active model found for type {model_type}")
                model_id = self.active_models[model_type]
            
            # Check cache
            if use_cache:
                cache_key = self._generate_cache_key(model_id, features)
                if cache_key in self.prediction_cache:
                    cache_entry = self.prediction_cache[cache_key]
                    if datetime.utcnow() - cache_entry['timestamp'] < timedelta(minutes=5):
                        return cache_entry['predictions']
            
            # Load model and make predictions
            model = await self.load_model(model_id)
            predictions = model.predict(features)
            
            # Cache predictions
            if use_cache:
                cache_key = self._generate_cache_key(model_id, features)
                self.prediction_cache[cache_key] = {
                    'predictions': predictions,
                    'timestamp': datetime.utcnow()
                }
            
            # Track prediction
            await self._track_prediction(model_id, len(features))
            
            return predictions
            
        except Exception as e:
            self.logger.error(f"Error making prediction: {str(e)}")
            raise MLException(f"Prediction failed: {str(e)}")
    
    def _generate_cache_key(self, model_id: str, features: pd.DataFrame) -> str:
        """Generate cache key for predictions"""
        try:
            # Create hash of features
            features_hash = pd.util.hash_pandas_object(features).sum()
            return f"{model_id}_{features_hash}"
        except Exception:
            return f"{model_id}_{hash(str(features.values.tobytes()))}"
    
    async def _track_prediction(self, model_id: str, sample_count: int) -> None:
        """Track prediction usage"""
        try:
            if model_id not in self.performance_history:
                self.performance_history[model_id] = []
            
            self.performance_history[model_id].append({
                'timestamp': datetime.utcnow().isoformat(),
                'sample_count': sample_count,
                'type': 'prediction'
            })
            
        except Exception as e:
            self.logger.error(f"Error tracking prediction: {str(e)}")
    
    async def evaluate_model(
        self,
        model_id: str,
        X_test: pd.DataFrame,
        y_test: pd.Series
    ) -> Dict[str, float]:
        """Evaluate model performance on test data"""
        try:
            model = await self.load_model(model_id)
            predictions = model.predict(X_test)
            
            metrics = {
                'test_mse': float(mean_squared_error(y_test, predictions)),
                'test_mae': float(mean_absolute_error(y_test, predictions)),
                'test_r2': float(r2_score(y_test, predictions))
            }
            
            # Update model metadata
            metadata = self.model_registry[model_id]
            metadata.performance_metrics.update(metrics)
            
            # Track evaluation
            if model_id not in self.performance_history:
                self.performance_history[model_id] = []
            
            self.performance_history[model_id].append({
                'timestamp': datetime.utcnow().isoformat(),
                'metrics': metrics,
                'type': 'evaluation',
                'test_samples': len(X_test)
            })
            
            await self._save_registry()
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Error evaluating model {model_id}: {str(e)}")
            raise MLException(f"Model evaluation failed: {str(e)}")
    
    async def start_ab_test(
        self,
        model_type: str,
        model_a_id: str,
        model_b_id: str,
        traffic_split: float = 0.5,
        test_duration_hours: int = 24
    ) -> str:
        """Start A/B test between two models"""
        try:
            test_id = f"ab_test_{uuid4().hex[:8]}"
            
            self.ab_tests[test_id] = {
                'model_type': model_type,
                'model_a_id': model_a_id,
                'model_b_id': model_b_id,
                'traffic_split': traffic_split,
                'start_time': datetime.utcnow(),
                'end_time': datetime.utcnow() + timedelta(hours=test_duration_hours),
                'results': {'model_a': [], 'model_b': []},
                'is_active': True
            }
            
            self.logger.info(f"Started A/B test {test_id} for {model_type}")
            return test_id
            
        except Exception as e:
            self.logger.error(f"Error starting A/B test: {str(e)}")
            raise MLException(f"A/B test creation failed: {str(e)}")
    
    async def get_model_info(self, model_id: str) -> Dict[str, Any]:
        """Get comprehensive model information"""
        try:
            if model_id not in self.model_registry:
                raise MLException(f"Model {model_id} not found")
            
            metadata = self.model_registry[model_id]
            
            return {
                'model_id': metadata.model_id,
                'model_type': metadata.model_type,
                'version': metadata.version,
                'created_at': metadata.created_at.isoformat(),
                'features': metadata.features,
                'target': metadata.target,
                'performance_metrics': metadata.performance_metrics,
                'hyperparameters': metadata.hyperparameters,
                'training_data_info': metadata.training_data_info,
                'last_used': metadata.last_used.isoformat() if metadata.last_used else None,
                'usage_count': metadata.usage_count,
                'is_active': metadata.is_active,
                'is_current_active': self.active_models.get(metadata.model_type) == model_id
            }
            
        except Exception as e:
            self.logger.error(f"Error getting model info: {str(e)}")
            raise MLException(f"Failed to get model info: {str(e)}")
    
    async def list_models(self, model_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all models or models of a specific type"""
        try:
            models = []
            for model_id, metadata in self.model_registry.items():
                if model_type is None or metadata.model_type == model_type:
                    model_info = await self.get_model_info(model_id)
                    models.append(model_info)
            
            return sorted(models, key=lambda x: x['created_at'], reverse=True)
            
        except Exception as e:
            self.logger.error(f"Error listing models: {str(e)}")
            raise MLException(f"Failed to list models: {str(e)}")
    
    async def deactivate_model(self, model_id: str) -> None:
        """Deactivate a model"""
        try:
            if model_id not in self.model_registry:
                raise MLException(f"Model {model_id} not found")
            
            metadata = self.model_registry[model_id]
            metadata.is_active = False
            
            # Remove from active models if it's currently active
            if metadata.model_type in self.active_models and self.active_models[metadata.model_type] == model_id:
                del self.active_models[metadata.model_type]
            
            await self._save_registry()
            self.logger.info(f"Deactivated model {model_id}")
            
        except Exception as e:
            self.logger.error(f"Error deactivating model: {str(e)}")
            raise MLException(f"Failed to deactivate model: {str(e)}")
    
    async def _save_registry(self) -> None:
        """Save model registry to disk"""
        try:
            registry_data = {}
            for model_id, metadata in self.model_registry.items():
                registry_data[model_id] = {
                    'model_id': metadata.model_id,
                    'model_type': metadata.model_type,
                    'version': metadata.version,
                    'created_at': metadata.created_at.isoformat(),
                    'features': metadata.features,
                    'target': metadata.target,
                    'performance_metrics': metadata.performance_metrics,
                    'hyperparameters': metadata.hyperparameters,
                    'training_data_info': metadata.training_data_info
                }
            
            registry_file = self.models_directory / "registry.json"
            with open(registry_file, 'w') as f:
                json.dump(registry_data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Error saving registry: {str(e)}")
            raise
    
    async def get_performance_history(self, model_id: str) -> List[Dict]:
        """Get performance history for a model"""
        return self.performance_history.get(model_id, [])
    
    async def cleanup_cache(self, max_age_minutes: int = 60) -> None:
        """Clean up old cache entries"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(minutes=max_age_minutes)
            
            keys_to_remove = []
            for key, entry in self.prediction_cache.items():
                if entry['timestamp'] < cutoff_time:
                    keys_to_remove.append(key)
            
            for key in keys_to_remove:
                del self.prediction_cache[key]
            
            if keys_to_remove:
                self.logger.info(f"Cleaned up {len(keys_to_remove)} cache entries")
                
        except Exception as e:
            self.logger.error(f"Error cleaning up cache: {str(e)}")
