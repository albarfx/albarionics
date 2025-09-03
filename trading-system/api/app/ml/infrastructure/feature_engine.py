"""
Feature Engineering Engine

This module provides comprehensive feature engineering capabilities for
trading ML models, including technical indicators, market microstructure
features, and time-based features.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from sklearn.feature_selection import SelectKBest, f_regression, mutual_info_regression
import talib

from app.core.exceptions import MLException

logger = logging.getLogger(__name__)


class FeatureEngine:
    """
    Advanced Feature Engineering Engine for Trading ML Models
    
    Provides comprehensive feature engineering including:
    - Technical indicators
    - Market microstructure features
    - Time-based features
    - Statistical features
    - Feature selection and scaling
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        self.scalers: Dict[str, Any] = {}
        self.feature_selectors: Dict[str, Any] = {}
        self.feature_metadata: Dict[str, Dict] = {}
        
    def create_features(
        self,
        data: pd.DataFrame,
        feature_config: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """
        Create comprehensive feature set from market data
        
        Args:
            data: OHLCV market data
            feature_config: Configuration for feature creation
            
        Returns:
            DataFrame with engineered features
        """
        try:
            self.logger.info("Creating features from market data")
            
            if data.empty:
                raise MLException("Input data is empty")
            
            # Validate required columns
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            missing_columns = [col for col in required_columns if col not in data.columns]
            if missing_columns:
                raise MLException(f"Missing required columns: {missing_columns}")
            
            feature_config = feature_config or {}
            features_df = data.copy()
            
            # Technical indicators
            if feature_config.get('technical_indicators', True):
                features_df = self._add_technical_indicators(features_df, feature_config)
            
            # Price-based features
            if feature_config.get('price_features', True):
                features_df = self._add_price_features(features_df, feature_config)
            
            # Volume-based features
            if feature_config.get('volume_features', True):
                features_df = self._add_volume_features(features_df, feature_config)
            
            # Time-based features
            if feature_config.get('time_features', True):
                features_df = self._add_time_features(features_df, feature_config)
            
            # Statistical features
            if feature_config.get('statistical_features', True):
                features_df = self._add_statistical_features(features_df, feature_config)
            
            # Market microstructure features
            if feature_config.get('microstructure_features', True):
                features_df = self._add_microstructure_features(features_df, feature_config)
            
            # Lag features
            if feature_config.get('lag_features', True):
                features_df = self._add_lag_features(features_df, feature_config)
            
            # Clean up features
            features_df = self._clean_features(features_df)
            
            self.logger.info(f"Created {len(features_df.columns)} features")
            return features_df
            
        except Exception as e:
            self.logger.error(f"Error creating features: {str(e)}")
            raise MLException(f"Feature creation failed: {str(e)}")
    
    def _add_technical_indicators(
        self, 
        data: pd.DataFrame, 
        config: Dict[str, Any]
    ) -> pd.DataFrame:
        """Add technical indicator features"""
        try:
            df = data.copy()
            
            # Price arrays for TA-Lib
            open_prices = df['open'].values
            high_prices = df['high'].values
            low_prices = df['low'].values
            close_prices = df['close'].values
            volumes = df['volume'].values
            
            # Moving Averages
            periods = config.get('ma_periods', [5, 10, 20, 50, 100, 200])
            for period in periods:
                if len(df) >= period:
                    df[f'sma_{period}'] = talib.SMA(close_prices, timeperiod=period)
                    df[f'ema_{period}'] = talib.EMA(close_prices, timeperiod=period)
                    df[f'wma_{period}'] = talib.WMA(close_prices, timeperiod=period)
            
            # RSI
            rsi_periods = config.get('rsi_periods', [14, 21])
            for period in rsi_periods:
                if len(df) >= period:
                    df[f'rsi_{period}'] = talib.RSI(close_prices, timeperiod=period)
            
            # MACD
            df['macd'], df['macd_signal'], df['macd_histogram'] = talib.MACD(close_prices)
            
            # Bollinger Bands
            bb_periods = config.get('bb_periods', [20])
            for period in bb_periods:
                if len(df) >= period:
                    bb_upper, bb_middle, bb_lower = talib.BBANDS(close_prices, timeperiod=period)
                    df[f'bb_upper_{period}'] = bb_upper
                    df[f'bb_middle_{period}'] = bb_middle
                    df[f'bb_lower_{period}'] = bb_lower
                    df[f'bb_width_{period}'] = (bb_upper - bb_lower) / bb_middle
                    df[f'bb_position_{period}'] = (close_prices - bb_lower) / (bb_upper - bb_lower)
            
            # Stochastic
            stoch_periods = config.get('stoch_periods', [14])
            for period in stoch_periods:
                if len(df) >= period:
                    stoch_k, stoch_d = talib.STOCH(high_prices, low_prices, close_prices, 
                                                  fastk_period=period, slowk_period=3, slowd_period=3)
                    df[f'stoch_k_{period}'] = stoch_k
                    df[f'stoch_d_{period}'] = stoch_d
            
            # Williams %R
            willr_periods = config.get('willr_periods', [14])
            for period in willr_periods:
                if len(df) >= period:
                    df[f'willr_{period}'] = talib.WILLR(high_prices, low_prices, close_prices, timeperiod=period)
            
            # ADX (Average Directional Index)
            adx_periods = config.get('adx_periods', [14])
            for period in adx_periods:
                if len(df) >= period:
                    df[f'adx_{period}'] = talib.ADX(high_prices, low_prices, close_prices, timeperiod=period)
                    df[f'di_plus_{period}'] = talib.PLUS_DI(high_prices, low_prices, close_prices, timeperiod=period)
                    df[f'di_minus_{period}'] = talib.MINUS_DI(high_prices, low_prices, close_prices, timeperiod=period)
            
            # CCI (Commodity Channel Index)
            cci_periods = config.get('cci_periods', [14])
            for period in cci_periods:
                if len(df) >= period:
                    df[f'cci_{period}'] = talib.CCI(high_prices, low_prices, close_prices, timeperiod=period)
            
            # ATR (Average True Range)
            atr_periods = config.get('atr_periods', [14])
            for period in atr_periods:
                if len(df) >= period:
                    df[f'atr_{period}'] = talib.ATR(high_prices, low_prices, close_prices, timeperiod=period)
            
            # OBV (On Balance Volume)
            df['obv'] = talib.OBV(close_prices, volumes)
            
            # Money Flow Index
            mfi_periods = config.get('mfi_periods', [14])
            for period in mfi_periods:
                if len(df) >= period:
                    df[f'mfi_{period}'] = talib.MFI(high_prices, low_prices, close_prices, volumes, timeperiod=period)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding technical indicators: {str(e)}")
            return data
    
    def _add_price_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add price-based features"""
        try:
            df = data.copy()
            
            # Basic price features
            df['hl_ratio'] = df['high'] / df['low']
            df['oc_ratio'] = df['open'] / df['close']
            df['price_range'] = df['high'] - df['low']
            df['body_size'] = abs(df['close'] - df['open'])
            df['upper_shadow'] = df['high'] - df[['open', 'close']].max(axis=1)
            df['lower_shadow'] = df[['open', 'close']].min(axis=1) - df['low']
            
            # Price changes
            periods = config.get('price_change_periods', [1, 2, 3, 5, 10])
            for period in periods:
                df[f'price_change_{period}'] = df['close'].pct_change(periods=period)
                df[f'price_change_abs_{period}'] = df['close'].diff(periods=period)
                df[f'high_change_{period}'] = df['high'].pct_change(periods=period)
                df[f'low_change_{period}'] = df['low'].pct_change(periods=period)
            
            # Gap features
            df['gap'] = df['open'] - df['close'].shift(1)
            df['gap_pct'] = df['gap'] / df['close'].shift(1)
            df['is_gap_up'] = (df['gap'] > 0).astype(int)
            df['is_gap_down'] = (df['gap'] < 0).astype(int)
            
            # Candlestick patterns (simplified)
            df['is_doji'] = (abs(df['body_size']) < (df['price_range'] * 0.1)).astype(int)
            df['is_hammer'] = ((df['lower_shadow'] > df['body_size'] * 2) & 
                              (df['upper_shadow'] < df['body_size'] * 0.5)).astype(int)
            df['is_shooting_star'] = ((df['upper_shadow'] > df['body_size'] * 2) & 
                                     (df['lower_shadow'] < df['body_size'] * 0.5)).astype(int)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding price features: {str(e)}")
            return data
    
    def _add_volume_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add volume-based features"""
        try:
            df = data.copy()
            
            # Volume moving averages
            periods = config.get('volume_ma_periods', [5, 10, 20, 50])
            for period in periods:
                if len(df) >= period:
                    df[f'volume_ma_{period}'] = df['volume'].rolling(window=period).mean()
                    df[f'volume_ratio_{period}'] = df['volume'] / df[f'volume_ma_{period}']
            
            # Volume changes
            periods = config.get('volume_change_periods', [1, 2, 3, 5])
            for period in periods:
                df[f'volume_change_{period}'] = df['volume'].pct_change(periods=period)
            
            # Volume-price features
            df['volume_price'] = df['volume'] * df['close']
            df['vwap'] = (df['volume_price'].cumsum() / df['volume'].cumsum())
            
            # Volume patterns
            df['volume_spike'] = (df['volume'] > df['volume'].rolling(20).mean() * 2).astype(int)
            df['volume_dry'] = (df['volume'] < df['volume'].rolling(20).mean() * 0.5).astype(int)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding volume features: {str(e)}")
            return data
    
    def _add_time_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add time-based features"""
        try:
            df = data.copy()
            
            if not isinstance(df.index, pd.DatetimeIndex):
                return df
            
            # Basic time features
            df['hour'] = df.index.hour
            df['day_of_week'] = df.index.dayofweek
            df['day_of_month'] = df.index.day
            df['month'] = df.index.month
            df['quarter'] = df.index.quarter
            df['year'] = df.index.year
            
            # Cyclical encoding
            df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
            df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
            df['day_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
            df['day_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)
            df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
            df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)
            
            # Market session features
            df['is_asian_session'] = ((df['hour'] >= 0) & (df['hour'] < 8)).astype(int)
            df['is_european_session'] = ((df['hour'] >= 8) & (df['hour'] < 16)).astype(int)
            df['is_american_session'] = ((df['hour'] >= 16) & (df['hour'] < 24)).astype(int)
            
            # Weekend/weekday
            df['is_weekend'] = (df['day_of_week'] >= 5).astype(int)
            df['is_weekday'] = (df['day_of_week'] < 5).astype(int)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding time features: {str(e)}")
            return data
    
    def _add_statistical_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add statistical features"""
        try:
            df = data.copy()
            
            # Rolling statistics
            windows = config.get('stat_windows', [5, 10, 20, 50])
            for window in windows:
                if len(df) >= window:
                    # Price statistics
                    df[f'price_mean_{window}'] = df['close'].rolling(window).mean()
                    df[f'price_std_{window}'] = df['close'].rolling(window).std()
                    df[f'price_skew_{window}'] = df['close'].rolling(window).skew()
                    df[f'price_kurt_{window}'] = df['close'].rolling(window).kurt()
                    df[f'price_min_{window}'] = df['close'].rolling(window).min()
                    df[f'price_max_{window}'] = df['close'].rolling(window).max()
                    
                    # Z-score
                    df[f'price_zscore_{window}'] = ((df['close'] - df[f'price_mean_{window}']) / 
                                                   df[f'price_std_{window}'])
                    
                    # Percentile rank
                    df[f'price_rank_{window}'] = df['close'].rolling(window).rank(pct=True)
                    
                    # Volume statistics
                    df[f'volume_mean_{window}'] = df['volume'].rolling(window).mean()
                    df[f'volume_std_{window}'] = df['volume'].rolling(window).std()
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding statistical features: {str(e)}")
            return data
    
    def _add_microstructure_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add market microstructure features"""
        try:
            df = data.copy()
            
            # Bid-ask spread proxy (using high-low)
            df['spread_proxy'] = df['high'] - df['low']
            df['spread_pct'] = df['spread_proxy'] / df['close']
            
            # Price impact proxy
            df['price_impact'] = abs(df['close'] - df['open']) / df['volume']
            
            # Volatility measures
            windows = config.get('volatility_windows', [5, 10, 20])
            for window in windows:
                if len(df) >= window:
                    returns = df['close'].pct_change()
                    df[f'volatility_{window}'] = returns.rolling(window).std()
                    df[f'realized_vol_{window}'] = np.sqrt(252) * df[f'volatility_{window}']
            
            # Momentum indicators
            df['momentum_1'] = df['close'] / df['close'].shift(1) - 1
            df['momentum_5'] = df['close'] / df['close'].shift(5) - 1
            df['momentum_10'] = df['close'] / df['close'].shift(10) - 1
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding microstructure features: {str(e)}")
            return data
    
    def _add_lag_features(self, data: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
        """Add lagged features"""
        try:
            df = data.copy()
            
            # Key features to lag
            lag_features = config.get('lag_features', ['close', 'volume', 'rsi_14', 'macd'])
            lags = config.get('lags', [1, 2, 3, 5, 10])
            
            for feature in lag_features:
                if feature in df.columns:
                    for lag in lags:
                        df[f'{feature}_lag_{lag}'] = df[feature].shift(lag)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error adding lag features: {str(e)}")
            return data
    
    def _clean_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Clean and validate features"""
        try:
            df = data.copy()
            
            # Remove infinite values
            df = df.replace([np.inf, -np.inf], np.nan)
            
            # Remove columns with too many NaN values
            nan_threshold = 0.5  # Remove columns with >50% NaN
            df = df.dropna(axis=1, thresh=int(len(df) * (1 - nan_threshold)))
            
            # Forward fill remaining NaN values
            df = df.fillna(method='ffill')
            
            # Drop remaining NaN rows
            df = df.dropna()
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error cleaning features: {str(e)}")
            return data
    
    def select_features(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        method: str = 'mutual_info',
        k: int = 50,
        feature_set_name: str = 'default'
    ) -> pd.DataFrame:
        """
        Select best features using various methods
        
        Args:
            X: Feature matrix
            y: Target variable
            method: Selection method ('mutual_info', 'f_regression', 'correlation')
            k: Number of features to select
            feature_set_name: Name for the feature set
            
        Returns:
            Selected features DataFrame
        """
        try:
            self.logger.info(f"Selecting {k} features using {method}")
            
            if method == 'mutual_info':
                selector = SelectKBest(score_func=mutual_info_regression, k=k)
            elif method == 'f_regression':
                selector = SelectKBest(score_func=f_regression, k=k)
            elif method == 'correlation':
                # Custom correlation-based selection
                correlations = X.corrwith(y).abs().sort_values(ascending=False)
                selected_features = correlations.head(k).index.tolist()
                self.feature_selectors[feature_set_name] = selected_features
                return X[selected_features]
            else:
                raise MLException(f"Unknown feature selection method: {method}")
            
            X_selected = selector.fit_transform(X, y)
            selected_features = X.columns[selector.get_support()].tolist()
            
            # Store selector for future use
            self.feature_selectors[feature_set_name] = selector
            
            # Store feature metadata
            self.feature_metadata[feature_set_name] = {
                'method': method,
                'k': k,
                'selected_features': selected_features,
                'feature_scores': dict(zip(selected_features, selector.scores_[selector.get_support()]))
            }
            
            self.logger.info(f"Selected features: {selected_features}")
            return pd.DataFrame(X_selected, columns=selected_features, index=X.index)
            
        except Exception as e:
            self.logger.error(f"Error selecting features: {str(e)}")
            raise MLException(f"Feature selection failed: {str(e)}")
    
    def scale_features(
        self,
        X: pd.DataFrame,
        method: str = 'standard',
        feature_set_name: str = 'default',
        fit: bool = True
    ) -> pd.DataFrame:
        """
        Scale features using various methods
        
        Args:
            X: Feature matrix
            method: Scaling method ('standard', 'minmax', 'robust')
            feature_set_name: Name for the feature set
            fit: Whether to fit the scaler
            
        Returns:
            Scaled features DataFrame
        """
        try:
            self.logger.info(f"Scaling features using {method}")
            
            if method == 'standard':
                scaler = StandardScaler()
            elif method == 'minmax':
                scaler = MinMaxScaler()
            elif method == 'robust':
                scaler = RobustScaler()
            else:
                raise MLException(f"Unknown scaling method: {method}")
            
            if fit:
                X_scaled = scaler.fit_transform(X)
                self.scalers[feature_set_name] = scaler
            else:
                if feature_set_name not in self.scalers:
                    raise MLException(f"No fitted scaler found for {feature_set_name}")
                X_scaled = self.scalers[feature_set_name].transform(X)
            
            return pd.DataFrame(X_scaled, columns=X.columns, index=X.index)
            
        except Exception as e:
            self.logger.error(f"Error scaling features: {str(e)}")
            raise MLException(f"Feature scaling failed: {str(e)}")
    
    def get_feature_importance(
        self,
        feature_set_name: str = 'default'
    ) -> Optional[Dict[str, float]]:
        """Get feature importance scores"""
        return self.feature_metadata.get(feature_set_name, {}).get('feature_scores')
    
    def transform_new_data(
        self,
        data: pd.DataFrame,
        feature_set_name: str = 'default',
        feature_config: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """
        Transform new data using fitted transformers
        
        Args:
            data: New market data
            feature_set_name: Name of the feature set to use
            feature_config: Feature configuration
            
        Returns:
            Transformed features DataFrame
        """
        try:
            # Create features
            features = self.create_features(data, feature_config)
            
            # Apply feature selection if available
            if feature_set_name in self.feature_selectors:
                selector = self.feature_selectors[feature_set_name]
                if isinstance(selector, list):  # Correlation-based selection
                    features = features[selector]
                else:  # sklearn selector
                    features = features[features.columns[selector.get_support()]]
            
            # Apply scaling if available
            if feature_set_name in self.scalers:
                features = self.scale_features(features, feature_set_name=feature_set_name, fit=False)
            
            return features
            
        except Exception as e:
            self.logger.error(f"Error transforming new data: {str(e)}")
            raise MLException(f"Data transformation failed: {str(e)}")
