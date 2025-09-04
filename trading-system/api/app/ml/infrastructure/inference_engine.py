"""
Inference Engine

This module provides real-time ML inference capabilities with low-latency
prediction serving, caching, and performance monitoring.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
from dataclasses import dataclass
from collections import deque

from app.ml.infrastructure.model_manager import ModelManager
from app.ml.infrastructure.feature_engine import FeatureEngine
from app.core.exceptions import MLException

logger = logging.getLogger(__name__)


@dataclass
class PredictionRequest:
    """Prediction request container"""
    request_id: str
    model_type: str
    data: pd.DataFrame
    timestamp: datetime
    priority: int = 1
    callback: Optional[callable] = None


@dataclass
class PredictionResult:
    """Prediction result container"""
    request_id: str
    model_type: str
    model_id: str
    predictions: np.ndarray
    confidence_scores: Optional[np.ndarray]
    features_used: List[str]
    processing_time_ms: float
    timestamp: datetime
    metadata: Dict[str, Any]


class InferenceEngine:
    """
    High-Performance ML Inference Engine
    
    Provides real-time ML predictions with:
    - Low-latency inference serving
    - Prediction caching and batching
    - Performance monitoring
    - A/B testing support
    - Async processing capabilities
    """
    
    def __init__(
        self,
        model_manager: ModelManager,
        feature_engine: FeatureEngine,
        max_workers: int = 4,
        batch_size: int = 32,
        cache_ttl_seconds: int = 300
    ):
        self.model_manager = model_manager
        self.feature_engine = feature_engine
        self.max_workers = max_workers
        self.batch_size = batch_size
        self.cache_ttl_seconds = cache_ttl_seconds
        
        # Thread pool for CPU-intensive operations
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        
        # Request queue and batching
        self.request_queue = asyncio.Queue()
        self.batch_queue = deque()
        self.processing_requests = {}
        
        # Caching
        self.prediction_cache = {}
        self.cache_stats = {'hits': 0, 'misses': 0}
        
        # Performance monitoring
        self.performance_metrics = {
            'total_predictions': 0,
            'avg_latency_ms': 0.0,
            'predictions_per_second': 0.0,
            'error_count': 0,
            'cache_hit_rate': 0.0
        }
        self.latency_history = deque(maxlen=1000)
        
        # A/B testing
        self.ab_test_configs = {}
        
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        
        # Background tasks will be started when needed
        self._background_tasks_started = False
    
    def _start_background_tasks(self):
        """Start background processing tasks"""
        if not self._background_tasks_started:
            try:
                asyncio.create_task(self._process_request_queue())
                asyncio.create_task(self._batch_processor())
                asyncio.create_task(self._cache_cleanup_task())
                asyncio.create_task(self._metrics_update_task())
                self._background_tasks_started = True
                self.logger.info("Background tasks started successfully")
            except RuntimeError as e:
                # No event loop running, tasks will be started later
                self.logger.warning(f"Could not start background tasks: {str(e)}")
                self._background_tasks_started = False
    
    async def predict_async(
        self,
        model_type: str,
        data: pd.DataFrame,
        model_id: Optional[str] = None,
        priority: int = 1,
        use_cache: bool = True,
        feature_config: Optional[Dict[str, Any]] = None
    ) -> PredictionResult:
        """
        Asynchronous prediction with queuing
        
        Args:
            model_type: Type of model to use
            data: Input market data
            model_id: Specific model ID (optional)
            priority: Request priority (1=highest, 5=lowest)
            use_cache: Whether to use prediction cache
            feature_config: Feature engineering configuration
            
        Returns:
            Prediction result
        """
        # Ensure background tasks are started
        if not self._background_tasks_started:
            self._start_background_tasks()
            
        try:
            request_id = f"pred_{int(time.time() * 1000000)}"
            
            # Check cache first
            if use_cache:
                cache_result = await self._check_cache(model_type, data, model_id)
                if cache_result:
                    self.cache_stats['hits'] += 1
                    return cache_result
            
            self.cache_stats['misses'] += 1
            
            # Create prediction request
            request = PredictionRequest(
                request_id=request_id,
                model_type=model_type,
                data=data.copy(),
                timestamp=datetime.utcnow(),
                priority=priority
            )
            
            # Add to queue
            await self.request_queue.put(request)
            
            # Wait for result
            result = await self._wait_for_result(request_id)
            
            # Cache result
            if use_cache:
                await self._cache_result(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error in async prediction: {str(e)}")
            raise MLException(f"Async prediction failed: {str(e)}")
    
    async def predict_sync(
        self,
        model_type: str,
        data: pd.DataFrame,
        model_id: Optional[str] = None,
        use_cache: bool = True,
        feature_config: Optional[Dict[str, Any]] = None
    ) -> PredictionResult:
        """
        Synchronous prediction for immediate results
        
        Args:
            model_type: Type of model to use
            data: Input market data
            model_id: Specific model ID (optional)
            use_cache: Whether to use prediction cache
            feature_config: Feature engineering configuration
            
        Returns:
            Prediction result
        """
        try:
            start_time = time.time()
            
            # Check cache first
            if use_cache:
                cache_result = await self._check_cache(model_type, data, model_id)
                if cache_result:
                    self.cache_stats['hits'] += 1
                    return cache_result
            
            self.cache_stats['misses'] += 1
            
            # Process immediately
            result = await self._process_prediction(model_type, data, model_id, feature_config)
            
            # Update performance metrics
            processing_time = (time.time() - start_time) * 1000
            self.latency_history.append(processing_time)
            self.performance_metrics['total_predictions'] += 1
            
            # Cache result
            if use_cache:
                await self._cache_result(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error in sync prediction: {str(e)}")
            self.performance_metrics['error_count'] += 1
            raise MLException(f"Sync prediction failed: {str(e)}")
    
    async def predict_batch(
        self,
        requests: List[Tuple[str, pd.DataFrame]],
        model_id: Optional[str] = None,
        use_cache: bool = True,
        feature_config: Optional[Dict[str, Any]] = None
    ) -> List[PredictionResult]:
        """
        Batch prediction for multiple requests
        
        Args:
            requests: List of (model_type, data) tuples
            model_id: Specific model ID (optional)
            use_cache: Whether to use prediction cache
            feature_config: Feature engineering configuration
            
        Returns:
            List of prediction results
        """
        try:
            results = []
            
            # Group requests by model type
            grouped_requests = {}
            for i, (model_type, data) in enumerate(requests):
                if model_type not in grouped_requests:
                    grouped_requests[model_type] = []
                grouped_requests[model_type].append((i, data))
            
            # Process each group
            for model_type, type_requests in grouped_requests.items():
                # Combine data for batch processing
                batch_data = pd.concat([data for _, data in type_requests], ignore_index=True)
                
                # Make batch prediction
                batch_result = await self._process_prediction(model_type, batch_data, model_id, feature_config)
                
                # Split results back
                start_idx = 0
                for i, data in type_requests:
                    end_idx = start_idx + len(data)
                    
                    individual_result = PredictionResult(
                        request_id=f"batch_{i}",
                        model_type=model_type,
                        model_id=batch_result.model_id,
                        predictions=batch_result.predictions[start_idx:end_idx],
                        confidence_scores=batch_result.confidence_scores[start_idx:end_idx] if batch_result.confidence_scores is not None else None,
                        features_used=batch_result.features_used,
                        processing_time_ms=batch_result.processing_time_ms,
                        timestamp=batch_result.timestamp,
                        metadata=batch_result.metadata
                    )
                    
                    results.append((i, individual_result))
                    start_idx = end_idx
            
            # Sort results by original order
            results.sort(key=lambda x: x[0])
            return [result for _, result in results]
            
        except Exception as e:
            self.logger.error(f"Error in batch prediction: {str(e)}")
            raise MLException(f"Batch prediction failed: {str(e)}")
    
    async def _process_prediction(
        self,
        model_type: str,
        data: pd.DataFrame,
        model_id: Optional[str] = None,
        feature_config: Optional[Dict[str, Any]] = None
    ) -> PredictionResult:
        """Process a single prediction request"""
        try:
            start_time = time.time()
            request_id = f"proc_{int(time.time() * 1000000)}"
            
            # Feature engineering
            features = await self._run_in_executor(
                self.feature_engine.transform_new_data,
                data,
                'default',
                feature_config
            )
            
            # Get model predictions
            predictions = await self.model_manager.predict(
                model_type=model_type,
                features=features,
                model_id=model_id,
                use_cache=False  # We handle caching at inference level
            )
            
            # Calculate confidence scores if model supports it
            confidence_scores = await self._calculate_confidence_scores(
                model_type, features, predictions, model_id
            )
            
            # Determine actual model used
            actual_model_id = model_id or self.model_manager.active_models.get(model_type, 'unknown')
            
            processing_time = (time.time() - start_time) * 1000
            
            result = PredictionResult(
                request_id=request_id,
                model_type=model_type,
                model_id=actual_model_id,
                predictions=predictions,
                confidence_scores=confidence_scores,
                features_used=list(features.columns),
                processing_time_ms=processing_time,
                timestamp=datetime.utcnow(),
                metadata={
                    'feature_count': len(features.columns),
                    'sample_count': len(features),
                    'model_version': self.model_manager.model_registry.get(actual_model_id, {}).version if actual_model_id in self.model_manager.model_registry else 'unknown'
                }
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error processing prediction: {str(e)}")
            raise
    
    async def _calculate_confidence_scores(
        self,
        model_type: str,
        features: pd.DataFrame,
        predictions: np.ndarray,
        model_id: Optional[str] = None
    ) -> Optional[np.ndarray]:
        """Calculate confidence scores for predictions"""
        try:
            # This is a simplified confidence calculation
            # In practice, you might use model-specific methods like predict_proba
            # or ensemble variance for confidence estimation
            
            # For regression models, use prediction variance as confidence proxy
            if hasattr(predictions, 'std'):
                # If we have multiple predictions (ensemble), use variance
                confidence = 1.0 / (1.0 + np.var(predictions, axis=0))
            else:
                # Simple heuristic based on prediction magnitude
                confidence = 1.0 / (1.0 + np.abs(predictions) * 0.1)
            
            return confidence
            
        except Exception as e:
            self.logger.error(f"Error calculating confidence scores: {str(e)}")
            return None
    
    async def _run_in_executor(self, func, *args, **kwargs):
        """Run CPU-intensive function in thread pool"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(self.executor, func, *args, **kwargs)
    
    async def _check_cache(
        self,
        model_type: str,
        data: pd.DataFrame,
        model_id: Optional[str] = None
    ) -> Optional[PredictionResult]:
        """Check prediction cache"""
        try:
            cache_key = self._generate_cache_key(model_type, data, model_id)
            
            if cache_key in self.prediction_cache:
                cache_entry = self.prediction_cache[cache_key]
                
                # Check if cache entry is still valid
                if datetime.utcnow() - cache_entry['timestamp'] < timedelta(seconds=self.cache_ttl_seconds):
                    return cache_entry['result']
                else:
                    # Remove expired entry
                    del self.prediction_cache[cache_key]
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error checking cache: {str(e)}")
            return None
    
    async def _cache_result(self, result: PredictionResult) -> None:
        """Cache prediction result"""
        try:
            cache_key = f"{result.model_type}_{result.model_id}_{hash(str(result.predictions))}"
            
            self.prediction_cache[cache_key] = {
                'result': result,
                'timestamp': datetime.utcnow()
            }
            
        except Exception as e:
            self.logger.error(f"Error caching result: {str(e)}")
    
    def _generate_cache_key(
        self,
        model_type: str,
        data: pd.DataFrame,
        model_id: Optional[str] = None
    ) -> str:
        """Generate cache key for prediction"""
        try:
            data_hash = hash(str(data.values.tobytes()))
            model_key = model_id or self.model_manager.active_models.get(model_type, 'default')
            return f"{model_type}_{model_key}_{data_hash}"
        except Exception:
            return f"{model_type}_{model_id or 'default'}_{int(time.time())}"
    
    async def _process_request_queue(self):
        """Background task to process request queue"""
        while True:
            try:
                # Get request from queue
                request = await self.request_queue.get()
                
                # Add to processing
                self.processing_requests[request.request_id] = {
                    'request': request,
                    'future': asyncio.Future()
                }
                
                # Process request
                try:
                    result = await self._process_prediction(
                        request.model_type,
                        request.data,
                        feature_config=None
                    )
                    
                    # Set result
                    self.processing_requests[request.request_id]['future'].set_result(result)
                    
                except Exception as e:
                    self.processing_requests[request.request_id]['future'].set_exception(e)
                
            except Exception as e:
                self.logger.error(f"Error in request queue processing: {str(e)}")
                await asyncio.sleep(0.1)
    
    async def _batch_processor(self):
        """Background task for batch processing optimization"""
        while True:
            try:
                await asyncio.sleep(0.01)  # Small delay for batching
                
                if len(self.batch_queue) >= self.batch_size:
                    # Process batch
                    batch = []
                    for _ in range(min(self.batch_size, len(self.batch_queue))):
                        if self.batch_queue:
                            batch.append(self.batch_queue.popleft())
                    
                    if batch:
                        await self._process_batch(batch)
                
            except Exception as e:
                self.logger.error(f"Error in batch processor: {str(e)}")
                await asyncio.sleep(1)
    
    async def _process_batch(self, batch: List[PredictionRequest]):
        """Process a batch of requests"""
        try:
            # Group by model type
            grouped = {}
            for request in batch:
                if request.model_type not in grouped:
                    grouped[request.model_type] = []
                grouped[request.model_type].append(request)
            
            # Process each group
            for model_type, requests in grouped.items():
                # Combine data
                combined_data = pd.concat([req.data for req in requests], ignore_index=True)
                
                # Process batch
                result = await self._process_prediction(model_type, combined_data)
                
                # Split results
                start_idx = 0
                for request in requests:
                    end_idx = start_idx + len(request.data)
                    
                    individual_result = PredictionResult(
                        request_id=request.request_id,
                        model_type=model_type,
                        model_id=result.model_id,
                        predictions=result.predictions[start_idx:end_idx],
                        confidence_scores=result.confidence_scores[start_idx:end_idx] if result.confidence_scores is not None else None,
                        features_used=result.features_used,
                        processing_time_ms=result.processing_time_ms,
                        timestamp=result.timestamp,
                        metadata=result.metadata
                    )
                    
                    # Set result for waiting coroutine
                    if request.request_id in self.processing_requests:
                        self.processing_requests[request.request_id]['future'].set_result(individual_result)
                    
                    start_idx = end_idx
                    
        except Exception as e:
            self.logger.error(f"Error processing batch: {str(e)}")
            # Set exception for all requests in batch
            for request in batch:
                if request.request_id in self.processing_requests:
                    self.processing_requests[request.request_id]['future'].set_exception(e)
    
    async def _wait_for_result(self, request_id: str) -> PredictionResult:
        """Wait for prediction result"""
        try:
            if request_id in self.processing_requests:
                result = await self.processing_requests[request_id]['future']
                del self.processing_requests[request_id]
                return result
            else:
                raise MLException(f"Request {request_id} not found")
                
        except Exception as e:
            self.logger.error(f"Error waiting for result: {str(e)}")
            raise
    
    async def _cache_cleanup_task(self):
        """Background task to clean up expired cache entries"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                current_time = datetime.utcnow()
                expired_keys = []
                
                for key, entry in self.prediction_cache.items():
                    if current_time - entry['timestamp'] > timedelta(seconds=self.cache_ttl_seconds):
                        expired_keys.append(key)
                
                for key in expired_keys:
                    del self.prediction_cache[key]
                
                if expired_keys:
                    self.logger.info(f"Cleaned up {len(expired_keys)} expired cache entries")
                    
            except Exception as e:
                self.logger.error(f"Error in cache cleanup: {str(e)}")
    
    async def _metrics_update_task(self):
        """Background task to update performance metrics"""
        while True:
            try:
                await asyncio.sleep(10)  # Update every 10 seconds
                
                # Calculate average latency
                if self.latency_history:
                    self.performance_metrics['avg_latency_ms'] = sum(self.latency_history) / len(self.latency_history)
                
                # Calculate cache hit rate
                total_requests = self.cache_stats['hits'] + self.cache_stats['misses']
                if total_requests > 0:
                    self.performance_metrics['cache_hit_rate'] = self.cache_stats['hits'] / total_requests
                
                # Calculate predictions per second (rough estimate)
                if len(self.latency_history) > 0:
                    self.performance_metrics['predictions_per_second'] = 1000 / self.performance_metrics['avg_latency_ms']
                
            except Exception as e:
                self.logger.error(f"Error updating metrics: {str(e)}")
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics"""
        return {
            **self.performance_metrics,
            'cache_size': len(self.prediction_cache),
            'queue_size': self.request_queue.qsize(),
            'processing_requests': len(self.processing_requests)
        }
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            **self.cache_stats,
            'cache_size': len(self.prediction_cache),
            'cache_ttl_seconds': self.cache_ttl_seconds
        }
    
    async def clear_cache(self) -> None:
        """Clear prediction cache"""
        self.prediction_cache.clear()
        self.cache_stats = {'hits': 0, 'misses': 0}
        self.logger.info("Prediction cache cleared")
    
    async def shutdown(self) -> None:
        """Shutdown inference engine"""
        try:
            self.executor.shutdown(wait=True)
            await self.clear_cache()
            self.logger.info("Inference engine shutdown complete")
        except Exception as e:
            self.logger.error(f"Error during shutdown: {str(e)}")
