"""
Test suite for ML Infrastructure

Comprehensive tests for machine learning models, infrastructure components,
and API endpoints.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
import asyncio

from trading_system.api.app.ml import (
    PricePredictionModel,
    VolatilityForecastingModel,
    MarketRegimeModel,
    ModelManager,
    FeatureEngine,
    InferenceEngine
)
from trading_system.api.app.ml.models.price_prediction import PricePredictionConfig, PricePrediction
from trading_system.api.app.ml.models.volatility_forecasting import VolatilityForecastingConfig, VolatilityForecast
from trading_system.api.app.ml.models.market_regime import MarketRegimeConfig, MarketRegimeDetection

class TestFeatureEngine:
    """Test the FeatureEngine component."""
    
    @pytest.fixture
    def feature_engine(self):
        return FeatureEngine()
    
    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing."""
        dates = pd.date_range(start='2023-01-01', end='2023-12-31', freq='D')
        np.random.seed(42)
        
        # Generate realistic price data
        prices = 100 + np.cumsum(np.random.randn(len(dates)) * 0.02)
        
        data = pd.DataFrame({
            'open': prices + np.random.randn(len(dates)) * 0.1,
            'high': prices + np.abs(np.random.randn(len(dates)) * 0.2),
            'low': prices - np.abs(np.random.randn(len(dates)) * 0.2),
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }, index=dates)
        
        return data
    
    def test_create_features(self, feature_engine, sample_market_data):
        """Test feature creation."""
        features = feature_engine.create_features(
            sample_market_data, 
            ['technical', 'price', 'volume']
        )
        
        assert isinstance(features, pd.DataFrame)
        assert len(features) > 0
        assert 'rsi_14' in features.columns
        assert 'sma_20' in features.columns
        assert 'bb_upper' in features.columns
        assert 'volume_sma' in features.columns
    
    def test_feature_selection(self, feature_engine, sample_market_data):
        """Test feature selection functionality."""
        features = feature_engine.create_features(sample_market_data, ['technical'])
        
        # Create dummy target
        target = pd.Series(np.random.randn(len(features)), index=features.index)
        
        selected_features = feature_engine.select_features(features, target, k=10)
        
        assert isinstance(selected_features, pd.DataFrame)
        assert selected_features.shape[1] <= 10
    
    def test_feature_scaling(self, feature_engine, sample_market_data):
        """Test feature scaling."""
        features = feature_engine.create_features(sample_market_data, ['technical'])
        
        scaled_features, scaler = feature_engine.scale_features(features)
        
        assert isinstance(scaled_features, pd.DataFrame)
        assert scaled_features.shape == features.shape
        assert scaler is not None

class TestModelManager:
    """Test the ModelManager component."""
    
    @pytest.fixture
    def model_manager(self):
        return ModelManager()
    
    @pytest.mark.asyncio
    async def test_save_load_model_metadata(self, model_manager):
        """Test saving and loading model metadata."""
        metadata = {
            'model_name': 'test_model',
            'version': 'v1.0.0',
            'created_at': datetime.utcnow(),
            'performance': {'accuracy': 0.85}
        }
        
        # Save metadata
        await model_manager.save_model_metadata('test_model', metadata)
        
        # Load metadata
        loaded_metadata = await model_manager.load_model_metadata('test_model')
        
        assert loaded_metadata['model_name'] == metadata['model_name']
        assert loaded_metadata['version'] == metadata['version']
    
    @pytest.mark.asyncio
    async def test_list_models(self, model_manager):
        """Test listing all models."""
        # Save some test models
        for i in range(3):
            metadata = {
                'model_name': f'test_model_{i}',
                'version': f'v1.{i}.0',
                'created_at': datetime.utcnow()
            }
            await model_manager.save_model_metadata(f'test_model_{i}', metadata)
        
        models = await model_manager.list_models()
        
        assert isinstance(models, list)
        assert len(models) >= 3

class TestPricePredictionModel:
    """Test the PricePredictionModel."""
    
    @pytest.fixture
    def price_model(self):
        config = PricePredictionConfig(
            prediction_horizons=[1, 5],
            ensemble_models=['rf', 'ridge'],
            lookback_periods=50
        )
        return PricePredictionModel(config)
    
    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing."""
        dates = pd.date_range(start='2023-01-01', periods=200, freq='D')
        np.random.seed(42)
        
        prices = 100 + np.cumsum(np.random.randn(len(dates)) * 0.02)
        
        data = pd.DataFrame({
            'open': prices + np.random.randn(len(dates)) * 0.1,
            'high': prices + np.abs(np.random.randn(len(dates)) * 0.2),
            'low': prices - np.abs(np.random.randn(len(dates)) * 0.2),
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }, index=dates)
        
        return data
    
    @pytest.mark.asyncio
    async def test_train_model(self, price_model, sample_market_data):
        """Test model training."""
        result = await price_model.train_model('EURUSD', sample_market_data)
        
        assert isinstance(result, dict)
        assert 'symbol' in result
        assert 'training_time' in result
        assert 'models_trained' in result
        assert 'performance' in result
        assert result['symbol'] == 'EURUSD'
    
    @pytest.mark.asyncio
    async def test_predict_price(self, price_model, sample_market_data):
        """Test price prediction."""
        # First train the model
        await price_model.train_model('EURUSD', sample_market_data)
        
        # Then make prediction
        prediction = await price_model.predict_price('EURUSD', sample_market_data)
        
        assert isinstance(prediction, PricePrediction)
        assert prediction.symbol == 'EURUSD'
        assert isinstance(prediction.predictions, dict)
        assert isinstance(prediction.confidence_scores, dict)
        assert prediction.direction in ['up', 'down', 'neutral']
        assert 0 <= prediction.strength <= 1
    
    @pytest.mark.asyncio
    async def test_evaluate_model(self, price_model, sample_market_data):
        """Test model evaluation."""
        # Train model first
        await price_model.train_model('EURUSD', sample_market_data)
        
        # Evaluate on test data
        evaluation = await price_model.evaluate_model('EURUSD', sample_market_data[-50:])
        
        assert isinstance(evaluation, dict)
        assert 'symbol' in evaluation
        assert 'evaluation_time' in evaluation
        assert 'horizons' in evaluation

class TestVolatilityForecastingModel:
    """Test the VolatilityForecastingModel."""
    
    @pytest.fixture
    def volatility_model(self):
        config = VolatilityForecastingConfig(
            prediction_horizons=[1, 5],
            ensemble_models=['rf', 'ridge'],
            lookback_periods=50
        )
        return VolatilityForecastingModel(config)
    
    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing."""
        dates = pd.date_range(start='2023-01-01', periods=200, freq='D')
        np.random.seed(42)
        
        prices = 100 + np.cumsum(np.random.randn(len(dates)) * 0.02)
        
        data = pd.DataFrame({
            'open': prices + np.random.randn(len(dates)) * 0.1,
            'high': prices + np.abs(np.random.randn(len(dates)) * 0.2),
            'low': prices - np.abs(np.random.randn(len(dates)) * 0.2),
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }, index=dates)
        
        return data
    
    @pytest.mark.asyncio
    async def test_train_model(self, volatility_model, sample_market_data):
        """Test volatility model training."""
        result = await volatility_model.train_model('EURUSD', sample_market_data)
        
        assert isinstance(result, dict)
        assert 'symbol' in result
        assert 'training_time' in result
        assert 'models_trained' in result
        assert 'volatility_thresholds' in result
        assert result['symbol'] == 'EURUSD'
    
    @pytest.mark.asyncio
    async def test_forecast_volatility(self, volatility_model, sample_market_data):
        """Test volatility forecasting."""
        # First train the model
        await volatility_model.train_model('EURUSD', sample_market_data)
        
        # Then make forecast
        forecast = await volatility_model.forecast_volatility('EURUSD', sample_market_data)
        
        assert isinstance(forecast, VolatilityForecast)
        assert forecast.symbol == 'EURUSD'
        assert isinstance(forecast.forecasts, dict)
        assert isinstance(forecast.confidence_scores, dict)
        assert forecast.volatility_regime in ['low', 'medium', 'high', 'extreme']
        assert forecast.trend in ['increasing', 'decreasing', 'stable']
        assert 0 <= forecast.risk_level <= 1
    
    @pytest.mark.asyncio
    async def test_volatility_regime_analysis(self, volatility_model, sample_market_data):
        """Test volatility regime analysis."""
        # Train model first
        await volatility_model.train_model('EURUSD', sample_market_data)
        
        # Get regime analysis
        analysis = await volatility_model.get_volatility_regime_analysis('EURUSD')
        
        assert isinstance(analysis, dict)
        assert 'symbol' in analysis
        assert 'thresholds' in analysis
        assert 'regime_definitions' in analysis

class TestMarketRegimeModel:
    """Test the MarketRegimeModel."""
    
    @pytest.fixture
    def regime_model(self):
        config = MarketRegimeConfig(
            n_regimes=3,
            classification_models=['rf'],
            lookback_periods=50
        )
        return MarketRegimeModel(config)
    
    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing."""
        dates = pd.date_range(start='2023-01-01', periods=200, freq='D')
        np.random.seed(42)
        
        prices = 100 + np.cumsum(np.random.randn(len(dates)) * 0.02)
        
        data = pd.DataFrame({
            'open': prices + np.random.randn(len(dates)) * 0.1,
            'high': prices + np.abs(np.random.randn(len(dates)) * 0.2),
            'low': prices - np.abs(np.random.randn(len(dates)) * 0.2),
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }, index=dates)
        
        return data
    
    @pytest.mark.asyncio
    async def test_train_model(self, regime_model, sample_market_data):
        """Test regime model training."""
        result = await regime_model.train_model('EURUSD', sample_market_data)
        
        assert isinstance(result, dict)
        assert 'symbol' in result
        assert 'training_time' in result
        assert 'n_regimes_detected' in result
        assert 'regime_distribution' in result
        assert result['symbol'] == 'EURUSD'
    
    @pytest.mark.asyncio
    async def test_detect_regime(self, regime_model, sample_market_data):
        """Test regime detection."""
        # First train the model
        await regime_model.train_model('EURUSD', sample_market_data)
        
        # Then detect regime
        detection = await regime_model.detect_regime('EURUSD', sample_market_data)
        
        assert isinstance(detection, MarketRegimeDetection)
        assert detection.symbol == 'EURUSD'
        assert isinstance(detection.current_regime, str)
        assert 0 <= detection.regime_probability <= 1
        assert 0 <= detection.regime_confidence <= 1
        assert 0 <= detection.regime_stability <= 1
    
    @pytest.mark.asyncio
    async def test_regime_analysis(self, regime_model, sample_market_data):
        """Test regime analysis."""
        # Train model first
        await regime_model.train_model('EURUSD', sample_market_data)
        
        # Get regime analysis
        analysis = await regime_model.get_regime_analysis('EURUSD')
        
        assert isinstance(analysis, dict)
        assert 'symbol' in analysis
        assert 'regime_characteristics' in analysis
        assert 'transition_matrix' in analysis
        assert 'regime_mappings' in analysis

class TestInferenceEngine:
    """Test the InferenceEngine component."""
    
    @pytest.fixture
    def inference_engine(self):
        return InferenceEngine()
    
    @pytest.mark.asyncio
    async def test_predict_async(self, inference_engine):
        """Test async prediction."""
        # Mock model
        mock_model = Mock()
        mock_model.predict.return_value = np.array([1.2345])
        
        # Mock features
        features = np.array([[1, 2, 3, 4, 5]])
        
        result = await inference_engine.predict_async(
            model=mock_model,
            features=features,
            model_name='test_model'
        )
        
        assert isinstance(result, dict)
        assert 'prediction' in result
        assert 'model_name' in result
        assert 'prediction_time' in result
    
    def test_predict_sync(self, inference_engine):
        """Test synchronous prediction."""
        # Mock model
        mock_model = Mock()
        mock_model.predict.return_value = np.array([1.2345])
        
        # Mock features
        features = np.array([[1, 2, 3, 4, 5]])
        
        result = inference_engine.predict_sync(
            model=mock_model,
            features=features,
            model_name='test_model'
        )
        
        assert isinstance(result, dict)
        assert 'prediction' in result
        assert 'model_name' in result
        assert 'prediction_time' in result
    
    @pytest.mark.asyncio
    async def test_predict_batch(self, inference_engine):
        """Test batch prediction."""
        # Mock model
        mock_model = Mock()
        mock_model.predict.return_value = np.array([1.2345, 2.3456, 3.4567])
        
        # Mock batch features
        batch_features = [
            np.array([[1, 2, 3, 4, 5]]),
            np.array([[2, 3, 4, 5, 6]]),
            np.array([[3, 4, 5, 6, 7]])
        ]
        
        results = await inference_engine.predict_batch(
            model=mock_model,
            batch_features=batch_features,
            model_name='test_model'
        )
        
        assert isinstance(results, list)
        assert len(results) == 3
        for result in results:
            assert isinstance(result, dict)
            assert 'prediction' in result

class TestMLIntegration:
    """Integration tests for ML components."""
    
    @pytest.fixture
    def sample_market_data(self):
        """Create comprehensive sample market data."""
        dates = pd.date_range(start='2023-01-01', periods=300, freq='D')
        np.random.seed(42)
        
        # Generate more realistic price data with trends and volatility clustering
        returns = np.random.randn(len(dates)) * 0.02
        returns[:100] += 0.001  # Uptrend
        returns[100:200] -= 0.001  # Downtrend
        returns[200:] *= 2  # Higher volatility
        
        prices = 100 * np.exp(np.cumsum(returns))
        
        data = pd.DataFrame({
            'open': prices * (1 + np.random.randn(len(dates)) * 0.001),
            'high': prices * (1 + np.abs(np.random.randn(len(dates)) * 0.002)),
            'low': prices * (1 - np.abs(np.random.randn(len(dates)) * 0.002)),
            'close': prices,
            'volume': np.random.randint(1000, 10000, len(dates))
        }, index=dates)
        
        return data
    
    @pytest.mark.asyncio
    async def test_full_ml_pipeline(self, sample_market_data):
        """Test the complete ML pipeline."""
        symbol = 'EURUSD'
        
        # Initialize models
        price_model = PricePredictionModel()
        volatility_model = VolatilityForecastingModel()
        regime_model = MarketRegimeModel()
        
        # Split data
        train_data = sample_market_data[:-50]
        test_data = sample_market_data[-100:]
        
        # Train all models
        price_result = await price_model.train_model(symbol, train_data)
        volatility_result = await volatility_model.train_model(symbol, train_data)
        regime_result = await regime_model.train_model(symbol, train_data)
        
        # Verify training results
        assert price_result['symbol'] == symbol
        assert volatility_result['symbol'] == symbol
        assert regime_result['symbol'] == symbol
        
        # Make predictions
        price_prediction = await price_model.predict_price(symbol, test_data)
        volatility_forecast = await volatility_model.forecast_volatility(symbol, test_data)
        regime_detection = await regime_model.detect_regime(symbol, test_data)
        
        # Verify predictions
        assert price_prediction.symbol == symbol
        assert volatility_forecast.symbol == symbol
        assert regime_detection.symbol == symbol
        
        # Evaluate models
        price_eval = await price_model.evaluate_model(symbol, test_data)
        volatility_eval = await volatility_model.evaluate_model(symbol, test_data)
        regime_eval = await regime_model.evaluate_model(symbol, test_data)
        
        # Verify evaluations
        assert price_eval['symbol'] == symbol
        assert volatility_eval['symbol'] == symbol
        assert regime_eval['symbol'] == symbol
    
    @pytest.mark.asyncio
    async def test_model_performance_tracking(self, sample_market_data):
        """Test model performance tracking and comparison."""
        symbol = 'EURUSD'
        
        # Initialize models with different configurations
        price_model_1 = PricePredictionModel(PricePredictionConfig(
            ensemble_models=['rf', 'ridge']
        ))
        price_model_2 = PricePredictionModel(PricePredictionConfig(
            ensemble_models=['gb', 'svr']
        ))
        
        # Train both models
        result_1 = await price_model_1.train_model(symbol, sample_market_data)
        result_2 = await price_model_2.train_model(symbol, sample_market_data)
        
        # Compare performance
        perf_1 = await price_model_1.get_model_performance(symbol)
        perf_2 = await price_model_2.get_model_performance(symbol)
        
        assert isinstance(perf_1, dict)
        assert isinstance(perf_2, dict)
        
        # Both should have performance metrics
        for perf in [perf_1, perf_2]:
            for horizon in perf:
                assert isinstance(perf[horizon], dict)
                for model_name in perf[horizon]:
                    assert 'mse' in perf[horizon][model_name]
                    assert 'mae' in perf[horizon][model_name]
                    assert 'r2' in perf[horizon][model_name]

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
