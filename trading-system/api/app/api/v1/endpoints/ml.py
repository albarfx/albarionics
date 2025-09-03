"""
Machine Learning API Endpoints

REST API endpoints for ML model training, prediction, and management.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import Dict, List, Optional, Any
import pandas as pd
from datetime import datetime, timedelta
import logging

from ....core.database import get_db
from ....core.security import get_current_user
from ....schemas.auth import UserResponse
from ....ml import (
    PricePredictionModel, 
    VolatilityForecastingModel, 
    MarketRegimeModel,
    ModelManager,
    FeatureEngine,
    InferenceEngine
)
from ....services.market_data_service import MarketDataService
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

router = APIRouter()

# ML Model instances (in production, these would be managed by a model registry)
price_model = PricePredictionModel()
volatility_model = VolatilityForecastingModel()
regime_model = MarketRegimeModel()
model_manager = ModelManager()

@router.post("/models/price-prediction/train")
async def train_price_prediction_model(
    symbol: str,
    background_tasks: BackgroundTasks,
    lookback_days: int = 365,
    retrain: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Train price prediction model for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_days: Days of historical data to use
        retrain: Whether to retrain existing model
        
    Returns:
        Training job status and initial results
    """
    try:
        logger.info(f"Starting price prediction model training for {symbol}")
        
        # Get market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_days)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No market data found for {symbol}"
            )
        
        # Start training in background
        background_tasks.add_task(
            _train_price_model_background,
            symbol, market_data, retrain
        )
        
        return {
            "status": "training_started",
            "symbol": symbol,
            "data_points": len(market_data),
            "training_period": f"{start_date.date()} to {end_date.date()}",
            "estimated_completion": "5-10 minutes"
        }
        
    except Exception as e:
        logger.error(f"Error starting price prediction training: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models/price-prediction/predict/{symbol}")
async def predict_price(
    symbol: str,
    lookback_periods: int = 100,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate price predictions for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_periods: Number of recent periods for feature generation
        
    Returns:
        Price predictions with confidence scores
    """
    try:
        # Get recent market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_periods)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No recent market data found for {symbol}"
            )
        
        # Generate prediction
        prediction = await price_model.predict_price(symbol, market_data)
        
        return {
            "symbol": prediction.symbol,
            "current_price": prediction.current_price,
            "predictions": prediction.predictions,
            "confidence_scores": prediction.confidence_scores,
            "direction": prediction.direction,
            "strength": prediction.strength,
            "model_version": prediction.model_version,
            "prediction_time": prediction.prediction_time,
            "expires_at": prediction.expires_at
        }
        
    except Exception as e:
        logger.error(f"Error generating price prediction: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/volatility-forecasting/train")
async def train_volatility_model(
    symbol: str,
    background_tasks: BackgroundTasks,
    lookback_days: int = 365,
    retrain: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Train volatility forecasting model for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_days: Days of historical data to use
        retrain: Whether to retrain existing model
        
    Returns:
        Training job status and initial results
    """
    try:
        logger.info(f"Starting volatility forecasting model training for {symbol}")
        
        # Get market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_days)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No market data found for {symbol}"
            )
        
        # Start training in background
        background_tasks.add_task(
            _train_volatility_model_background,
            symbol, market_data, retrain
        )
        
        return {
            "status": "training_started",
            "symbol": symbol,
            "data_points": len(market_data),
            "training_period": f"{start_date.date()} to {end_date.date()}",
            "estimated_completion": "3-7 minutes"
        }
        
    except Exception as e:
        logger.error(f"Error starting volatility forecasting training: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models/volatility-forecasting/forecast/{symbol}")
async def forecast_volatility(
    symbol: str,
    lookback_periods: int = 100,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate volatility forecasts for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_periods: Number of recent periods for feature generation
        
    Returns:
        Volatility forecasts with confidence scores
    """
    try:
        # Get recent market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_periods)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No recent market data found for {symbol}"
            )
        
        # Generate forecast
        forecast = await volatility_model.forecast_volatility(symbol, market_data)
        
        return {
            "symbol": forecast.symbol,
            "current_volatility": forecast.current_volatility,
            "forecasts": forecast.forecasts,
            "confidence_scores": forecast.confidence_scores,
            "volatility_regime": forecast.volatility_regime,
            "trend": forecast.trend,
            "risk_level": forecast.risk_level,
            "model_version": forecast.model_version,
            "forecast_time": forecast.forecast_time,
            "expires_at": forecast.expires_at
        }
        
    except Exception as e:
        logger.error(f"Error generating volatility forecast: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/market-regime/train")
async def train_regime_model(
    symbol: str,
    background_tasks: BackgroundTasks,
    lookback_days: int = 365,
    retrain: bool = False,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Train market regime detection model for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_days: Days of historical data to use
        retrain: Whether to retrain existing model
        
    Returns:
        Training job status and initial results
    """
    try:
        logger.info(f"Starting market regime detection model training for {symbol}")
        
        # Get market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_days)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No market data found for {symbol}"
            )
        
        # Start training in background
        background_tasks.add_task(
            _train_regime_model_background,
            symbol, market_data, retrain
        )
        
        return {
            "status": "training_started",
            "symbol": symbol,
            "data_points": len(market_data),
            "training_period": f"{start_date.date()} to {end_date.date()}",
            "estimated_completion": "7-15 minutes"
        }
        
    except Exception as e:
        logger.error(f"Error starting market regime detection training: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models/market-regime/detect/{symbol}")
async def detect_market_regime(
    symbol: str,
    lookback_periods: int = 100,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Detect current market regime for a symbol.
    
    Args:
        symbol: Trading symbol
        lookback_periods: Number of recent periods for feature generation
        
    Returns:
        Market regime detection with confidence scores
    """
    try:
        # Get recent market data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_periods)
        
        market_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if market_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No recent market data found for {symbol}"
            )
        
        # Detect regime
        detection = await regime_model.detect_regime(symbol, market_data)
        
        return {
            "symbol": detection.symbol,
            "current_regime": detection.current_regime,
            "regime_probability": detection.regime_probability,
            "regime_confidence": detection.regime_confidence,
            "regime_duration": detection.regime_duration,
            "regime_stability": detection.regime_stability,
            "transition_probability": detection.transition_probability,
            "regime_characteristics": detection.regime_characteristics,
            "model_version": detection.model_version,
            "detection_time": detection.detection_time,
            "expires_at": detection.expires_at
        }
        
    except Exception as e:
        logger.error(f"Error detecting market regime: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models/status")
async def get_models_status(
    current_user: UserResponse = Depends(get_current_user)
):
    """
    Get status of all ML models.
    
    Returns:
        Status information for all models
    """
    try:
        # Get model registry information
        models_info = await model_manager.list_models()
        
        return {
            "models_count": len(models_info),
            "models": models_info,
            "infrastructure_status": {
                "price_prediction": "ready",
                "volatility_forecasting": "ready",
                "market_regime": "ready",
                "feature_engine": "ready",
                "inference_engine": "ready"
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting models status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/models/{model_type}/performance/{symbol}")
async def get_model_performance(
    model_type: str,
    symbol: str,
    current_user: UserResponse = Depends(get_current_user)
):
    """
    Get performance metrics for a specific model.
    
    Args:
        model_type: Type of model (price-prediction, volatility-forecasting, market-regime)
        symbol: Trading symbol
        
    Returns:
        Model performance metrics
    """
    try:
        if model_type == "price-prediction":
            performance = await price_model.get_model_performance(symbol)
            feature_importance = await price_model.get_feature_importance(symbol)
        elif model_type == "volatility-forecasting":
            performance = await volatility_model.get_model_performance(symbol)
            feature_importance = await volatility_model.get_feature_importance(symbol)
        elif model_type == "market-regime":
            performance = await regime_model.get_regime_analysis(symbol)
            feature_importance = {}
        else:
            raise HTTPException(
                status_code=400, 
                detail=f"Unknown model type: {model_type}"
            )
        
        return {
            "symbol": symbol,
            "model_type": model_type,
            "performance": performance,
            "feature_importance": feature_importance
        }
        
    except Exception as e:
        logger.error(f"Error getting model performance: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/evaluate")
async def evaluate_models(
    symbol: str,
    test_days: int = 90,
    model_types: Optional[List[str]] = None,
    current_user: UserResponse = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Evaluate model performance on test data.
    
    Args:
        symbol: Trading symbol
        test_days: Days of test data to use
        model_types: List of model types to evaluate
        
    Returns:
        Evaluation results for specified models
    """
    try:
        if model_types is None:
            model_types = ["price-prediction", "volatility-forecasting", "market-regime"]
        
        # Get test data
        market_data_service = MarketDataService(db)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=test_days)
        
        test_data = await market_data_service.get_historical_data(
            symbol, start_date, end_date
        )
        
        if test_data.empty:
            raise HTTPException(
                status_code=404, 
                detail=f"No test data found for {symbol}"
            )
        
        evaluation_results = {}
        
        # Evaluate each requested model type
        for model_type in model_types:
            try:
                if model_type == "price-prediction":
                    result = await price_model.evaluate_model(symbol, test_data)
                elif model_type == "volatility-forecasting":
                    result = await volatility_model.evaluate_model(symbol, test_data)
                elif model_type == "market-regime":
                    result = await regime_model.evaluate_model(symbol, test_data)
                else:
                    continue
                
                evaluation_results[model_type] = result
                
            except Exception as model_error:
                logger.warning(f"Error evaluating {model_type}: {model_error}")
                evaluation_results[model_type] = {"error": str(model_error)}
        
        return {
            "symbol": symbol,
            "test_period": f"{start_date.date()} to {end_date.date()}",
            "test_data_points": len(test_data),
            "evaluation_results": evaluation_results
        }
        
    except Exception as e:
        logger.error(f"Error evaluating models: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Background task functions

async def _train_price_model_background(symbol: str, market_data: pd.DataFrame, retrain: bool):
    """Background task for training price prediction model."""
    try:
        logger.info(f"Training price prediction model for {symbol} in background")
        result = await price_model.train_model(symbol, market_data, retrain)
        logger.info(f"Price prediction model training completed for {symbol}: {result}")
    except Exception as e:
        logger.error(f"Background price model training failed for {symbol}: {e}")

async def _train_volatility_model_background(symbol: str, market_data: pd.DataFrame, retrain: bool):
    """Background task for training volatility forecasting model."""
    try:
        logger.info(f"Training volatility forecasting model for {symbol} in background")
        result = await volatility_model.train_model(symbol, market_data, retrain)
        logger.info(f"Volatility forecasting model training completed for {symbol}: {result}")
    except Exception as e:
        logger.error(f"Background volatility model training failed for {symbol}: {e}")

async def _train_regime_model_background(symbol: str, market_data: pd.DataFrame, retrain: bool):
    """Background task for training market regime detection model."""
    try:
        logger.info(f"Training market regime detection model for {symbol} in background")
        result = await regime_model.train_model(symbol, market_data, retrain)
        logger.info(f"Market regime detection model training completed for {symbol}: {result}")
    except Exception as e:
        logger.error(f"Background regime model training failed for {symbol}: {e}")
