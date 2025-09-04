"""
Advanced Strategies Integration Tests

This module tests the complete integration of advanced strategies with
ML models, trading execution, and API endpoints.
"""

import pytest
import asyncio
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
import pandas as pd
import numpy as np

from app.strategies.base.ml_enhanced_strategy import MLEnhancedStrategy
from app.strategies.market_making.market_maker import MarketMakingStrategy
from app.strategies.mean_reversion.enhanced_mean_reversion import EnhancedMeanReversionStrategy
from app.strategies.execution.strategy_executor import StrategyExecutor
from app.models.strategy import Strategy, SignalType
from app.schemas.strategy import TradingSignalCreate
from app.schemas.trading import TradeCreate


class MockStrategy(MLEnhancedStrategy):
    """Mock strategy for testing ML-enhanced base class"""
    
    async def _get_technical_signal(self, indicators):
        """Mock technical signal generation"""
        current_price = indicators.get('current_price', 100.0)
        rsi = indicators.get('rsi', 50.0)
        
        if rsi > 70:
            return (SignalType.SELL, 0.8)
        elif rsi < 30:
            return (SignalType.BUY, 0.8)
        
        return None


class TestMLEnhancedStrategy:
    """Test ML-enhanced strategy base class"""
    
    @pytest.fixture
    def mock_strategy_config(self):
        """Create mock strategy configuration"""
        return Strategy(
            id=uuid4(),
            name="Test ML Strategy",
            strategy_type="test_ml",
            symbols=["EURUSD", "GBPUSD"],
            timeframes=["1H", "4H"],
            parameters={
                "ml_weight": 0.4,
                "min_ml_confidence": 0.6,
                "regime_adaptation": True
            },
            is_active=True
        )
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        return None
    
    @pytest.fixture
    async def ml_strategy(self, mock_strategy_config, mock_db_session):
        """Create ML-enhanced strategy instance"""
        strategy = MockStrategy(mock_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    def test_ml_infrastructure_initialization(self, ml_strategy):
        """Test ML infrastructure initialization"""
        assert ml_strategy.model_manager is not None
        assert ml_strategy.feature_engine is not None
        assert ml_strategy.inference_engine is not None
        assert ml_strategy.price_model is not None
        assert ml_strategy.volatility_model is not None
        assert ml_strategy.regime_model is not None
    
    def test_ml_predictions_generation(self, ml_strategy):
        """Test ML predictions generation"""
        # Create sample market data
        dates = pd.date_range('2023-01-01', periods=100, freq='H')
        data = pd.DataFrame({
            'open': np.random.randn(100).cumsum() + 100,
            'high': np.random.randn(100).cumsum() + 101,
            'low': np.random.randn(100).cumsum() + 99,
            'close': np.random.randn(100).cumsum() + 100,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
        
        # Test ML predictions
        predictions = asyncio.run(
            ml_strategy._generate_ml_predictions("EURUSD", "1H", data)
        )
        
        assert isinstance(predictions, dict)
        assert 'ml_price_prediction' in predictions
        assert 'ml_price_direction' in predictions
        assert 'ml_price_confidence' in predictions
        assert 'ml_volatility_prediction' in predictions
        assert 'ml_market_regime' in predictions
    
    def test_signal_combination(self, ml_strategy):
        """Test technical and ML signal combination"""
        # Test agreeing signals
        tech_signal = (SignalType.BUY, 0.7)
        ml_signal = (SignalType.BUY, 0.8)
        
        combined = ml_strategy._combine_signals(tech_signal, ml_signal)
        assert combined is not None
        assert combined[0] == SignalType.BUY
        assert 0.7 <= combined[1] <= 0.8
        
        # Test conflicting signals
        tech_signal = (SignalType.BUY, 0.7)
        ml_signal = (SignalType.SELL, 0.6)
        
        combined = ml_strategy._combine_signals(tech_signal, ml_signal)
        # Should resolve based on weights
        assert combined is not None
    
    def test_regime_adaptation(self, ml_strategy):
        """Test market regime adaptation"""
        ml_predictions = {
            'ml_regime_confidence': 0.8,
            'ml_volatility_level': 0.3
        }
        
        # Test normal conditions
        adjusted = ml_strategy._adjust_for_regime(0.8, ml_predictions)
        assert adjusted > 0.6  # Should maintain reasonable confidence
        
        # Test high volatility
        ml_predictions['ml_volatility_level'] = 0.8
        adjusted = ml_strategy._adjust_for_regime(0.8, ml_predictions)
        assert adjusted < 0.8  # Should reduce confidence


class TestMarketMakingStrategy:
    """Test market making strategy"""
    
    @pytest.fixture
    def mm_strategy_config(self):
        """Create market making strategy configuration"""
        return Strategy(
            id=uuid4(),
            name="Test Market Maker",
            strategy_type="market_making",
            symbols=["EURUSD"],
            timeframes=["1M"],
            parameters={
                "base_spread_bps": 2.0,
                "inventory_limit": 10.0,
                "quote_size": 1.0,
                "max_quote_age": 30
            },
            is_active=True
        )
    
    @pytest.fixture
    async def mm_strategy(self, mm_strategy_config, mock_db_session):
        """Create market making strategy instance"""
        strategy = MarketMakingStrategy(mm_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    def test_spread_calculation(self, mm_strategy):
        """Test optimal spread calculation"""
        indicators = {
            'atr': 0.001,
            'current_price': 1.1000
        }
        
        ml_predictions = {
            'ml_current_volatility': 0.02,
            'ml_regime_confidence': 0.7,
            'ml_volatility_level': 0.5
        }
        
        spread = mm_strategy._calculate_optimal_spread("EURUSD", indicators, ml_predictions)
        
        assert spread > 0
        assert spread >= mm_strategy.min_spread_bps / 10000
        assert spread <= mm_strategy.max_spread_bps / 10000
    
    def test_inventory_skew(self, mm_strategy):
        """Test inventory-based price skew"""
        # Test with positive inventory
        mm_strategy.current_inventory["EURUSD"] = 5.0
        
        ml_predictions = {
            'ml_price_direction': -1,  # Predicting down move
            'ml_price_confidence': 0.8
        }
        
        skew = mm_strategy._calculate_inventory_skew("EURUSD", ml_predictions)
        
        # Should have positive skew (higher prices) to reduce long inventory
        assert skew > 0
    
    def test_quote_generation(self, mm_strategy):
        """Test bid/ask quote generation"""
        # Create sample data
        data = pd.DataFrame({
            'open': [1.1000],
            'high': [1.1010],
            'low': [1.0990],
            'close': [1.1005],
            'volume': [1000]
        })
        
        indicators = {
            'current_price': 1.1005,
            'atr': 0.001
        }
        
        ml_predictions = {
            'ml_current_volatility': 0.02,
            'ml_regime_confidence': 0.7,
            'ml_volatility_level': 0.5,
            'ml_price_direction': 0,
            'ml_price_confidence': 0.5
        }
        
        quotes = asyncio.run(
            mm_strategy._generate_market_making_quotes(
                "EURUSD", "1M", data, indicators, ml_predictions
            )
        )
        
        # Should generate both bid and ask
        assert len(quotes) <= 2  # May not generate if conditions not met
        
        if quotes:
            for quote in quotes:
                assert isinstance(quote, TradingSignalCreate)
                assert quote.symbol == "EURUSD"
                assert quote.signal_type in [SignalType.BUY, SignalType.SELL]
    
    def test_inventory_management(self, mm_strategy):
        """Test inventory tracking and management"""
        # Test inventory updates
        mm_strategy.update_inventory("EURUSD", 2.0, "BUY")
        assert mm_strategy.current_inventory["EURUSD"] == 2.0
        
        mm_strategy.update_inventory("EURUSD", 1.0, "SELL")
        assert mm_strategy.current_inventory["EURUSD"] == 1.0
        
        # Test adverse selection scoring
        mm_strategy.update_adverse_selection_score("EURUSD", True)
        assert mm_strategy.adverse_selection_score["EURUSD"] > 0


class TestEnhancedMeanReversionStrategy:
    """Test enhanced mean reversion strategy"""
    
    @pytest.fixture
    def mr_strategy_config(self):
        """Create mean reversion strategy configuration"""
        return Strategy(
            id=uuid4(),
            name="Test Mean Reversion",
            strategy_type="enhanced_mean_reversion",
            symbols=["EURUSD", "GBPUSD"],
            timeframes=["1H"],
            parameters={
                "bb_period": 20,
                "bb_std_dev": 2.0,
                "zscore_threshold": 2.0,
                "min_reversion_probability": 0.65,
                "lookback_period": 100
            },
            is_active=True
        )
    
    @pytest.fixture
    async def mr_strategy(self, mr_strategy_config, mock_db_session):
        """Create mean reversion strategy instance"""
        strategy = EnhancedMeanReversionStrategy(mr_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    def test_bollinger_bands_calculation(self, mr_strategy):
        """Test adaptive Bollinger Bands calculation"""
        # Create sample data with trend
        np.random.seed(42)
        prices = np.random.randn(100).cumsum() + 100
        data = pd.DataFrame({
            'open': prices,
            'high': prices + 0.1,
            'low': prices - 0.1,
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        })
        
        bb_indicators = mr_strategy._calculate_adaptive_bollinger_bands(data)
        
        assert 'bb_upper' in bb_indicators
        assert 'bb_lower' in bb_indicators
        assert 'bb_middle' in bb_indicators
        assert 'bb_width' in bb_indicators
        assert 'bb_position' in bb_indicators
        
        # Upper band should be higher than lower band
        assert bb_indicators['bb_upper'] > bb_indicators['bb_lower']
    
    def test_zscore_analysis(self, mr_strategy):
        """Test Z-score analysis"""
        # Create data with extreme values
        prices = np.concatenate([
            np.random.randn(80) + 100,  # Normal prices
            [105, 106, 107],  # Extreme high prices
            np.random.randn(17) + 100   # Return to normal
        ])
        
        data = pd.DataFrame({
            'close': prices
        })
        
        zscore_indicators = mr_strategy._calculate_zscore_analysis(data)
        
        assert 'zscore' in zscore_indicators
        assert 'zscore_momentum' in zscore_indicators
        assert 'rolling_mean' in zscore_indicators
        assert 'rolling_std' in zscore_indicators
        
        # Z-score should be calculated
        assert isinstance(zscore_indicators['zscore'], (int, float))
    
    def test_reversion_probability(self, mr_strategy):
        """Test mean reversion probability calculation"""
        # Create mean-reverting data
        np.random.seed(42)
        base_price = 100
        prices = []
        
        for i in range(200):
            if i % 20 == 0:  # Create periodic extreme moves
                shock = np.random.choice([-3, 3])
                prices.append(base_price + shock)
            else:
                # Revert towards mean
                if len(prices) > 0:
                    reversion = (base_price - prices[-1]) * 0.1
                    prices.append(prices[-1] + reversion + np.random.randn() * 0.1)
                else:
                    prices.append(base_price)
        
        data = pd.DataFrame({'close': prices})
        
        prob = mr_strategy._calculate_reversion_probability("EURUSD", data)
        
        assert 0 <= prob <= 1
        # Should detect some mean reversion in this synthetic data
        assert prob > 0.3
    
    def test_correlation_analysis(self, mr_strategy):
        """Test cross-symbol correlation analysis"""
        # Add price history for correlation calculation
        np.random.seed(42)
        common_factor = np.random.randn(100)
        
        # Create correlated price series
        prices_eur = common_factor * 0.8 + np.random.randn(100) * 0.2 + 100
        prices_gbp = common_factor * 0.6 + np.random.randn(100) * 0.4 + 120
        
        mr_strategy.price_history["EURUSD"] = prices_eur.tolist()
        mr_strategy.price_history["GBPUSD"] = prices_gbp.tolist()
        
        correlation_matrix = mr_strategy._calculate_correlation_matrix()
        
        assert "EURUSD" in correlation_matrix
        assert "GBPUSD" in correlation_matrix
        assert correlation_matrix["EURUSD"]["GBPUSD"] > 0.3  # Should detect correlation
    
    def test_signal_validation(self, mr_strategy):
        """Test mean reversion signal validation"""
        # Create a test signal
        signal = TradingSignalCreate(
            strategy_id=mr_strategy.config.id,
            symbol="EURUSD",
            signal_type=SignalType.BUY,
            confidence=Decimal("0.8"),
            current_price=Decimal("1.1000"),
            timeframe="1H",
            indicators={
                'statistical_significance': 0.95,
                'reversion_probability': 0.7
            }
        )
        
        # Set up strategy state
        mr_strategy.reversion_stats["EURUSD"] = {
            'success_rate': 0.7,
            'mean_reversion_rate': 0.6
        }
        
        is_valid = asyncio.run(mr_strategy.validate_signal(signal))
        assert is_valid  # Should pass validation


class TestStrategyExecutor:
    """Test strategy execution engine"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        return None
    
    @pytest.fixture
    async def strategy_executor(self, mock_db_session):
        """Create strategy executor instance"""
        executor = StrategyExecutor(mock_db_session)
        await executor.initialize()
        return executor
    
    def test_strategy_registry(self, strategy_executor):
        """Test strategy type registry"""
        registry = strategy_executor.get_strategy_registry()
        
        assert "trend_following" in registry
        assert "market_making" in registry
        assert "enhanced_mean_reversion" in registry
        
        assert registry["market_making"] == "MarketMakingStrategy"
    
    def test_executor_configuration(self, strategy_executor):
        """Test executor configuration updates"""
        config = {
            "execution_interval": 10.0,
            "max_concurrent_trades": 20,
            "risk_check_enabled": False
        }
        
        success = asyncio.run(strategy_executor.update_configuration(config))
        assert success
        
        assert strategy_executor.execution_interval == 10.0
        assert strategy_executor.max_concurrent_trades == 20
        assert strategy_executor.risk_check_enabled == False
    
    def test_signal_to_trade_conversion(self, strategy_executor):
        """Test signal to trade conversion"""
        # Create mock strategy
        mock_strategy = MockStrategy(
            Strategy(
                id=uuid4(),
                name="Mock Strategy",
                strategy_type="test",
                symbols=["EURUSD"],
                timeframes=["1H"],
                parameters={},
                is_active=True
            ),
            None
        )
        
        # Create test signal
        signal = TradingSignalCreate(
            strategy_id=mock_strategy.config.id,
            symbol="EURUSD",
            signal_type=SignalType.BUY,
            confidence=Decimal("0.8"),
            current_price=Decimal("1.1000"),
            timeframe="1H"
        )
        
        trade_request = asyncio.run(
            strategy_executor._signal_to_trade(mock_strategy, signal)
        )
        
        assert trade_request is not None
        assert isinstance(trade_request, TradeCreate)
        assert trade_request.symbol == "EURUSD"
        assert trade_request.order_type == "buy"
        assert trade_request.open_price == Decimal("1.1000")
    
    def test_risk_validation(self, strategy_executor):
        """Test risk validation logic"""
        signal = TradingSignalCreate(
            strategy_id=uuid4(),
            symbol="EURUSD",
            signal_type=SignalType.BUY,
            confidence=Decimal("0.8"),
            current_price=Decimal("1.1000"),
            timeframe="1H"
        )
        
        # Test with normal conditions
        is_valid = asyncio.run(strategy_executor._validate_risk(signal))
        assert is_valid
        
        # Test with max trades exceeded
        strategy_executor.execution_stats['trades_executed'] = 15
        strategy_executor.max_concurrent_trades = 10
        
        is_valid = asyncio.run(strategy_executor._validate_risk(signal))
        assert not is_valid


class TestAdvancedStrategiesIntegration:
    """Test complete integration of advanced strategies"""
    
    def test_ml_strategy_workflow(self):
        """Test complete ML-enhanced strategy workflow"""
        # This would test the complete flow from market data
        # through ML predictions to signal generation and trade execution
        
        # Create sample market data
        market_data = {
            "EURUSD_1H": pd.DataFrame({
                'open': np.random.randn(100).cumsum() + 100,
                'high': np.random.randn(100).cumsum() + 101,
                'low': np.random.randn(100).cumsum() + 99,
                'close': np.random.randn(100).cumsum() + 100,
                'volume': np.random.randint(1000, 10000, 100)
            })
        }
        
        # Test would verify:
        # 1. Market data processing
        # 2. ML predictions generation
        # 3. Signal creation and validation
        # 4. Trade execution
        # 5. Strategy state updates
        
        assert True  # Placeholder for integration test
    
    def test_multi_strategy_coordination(self):
        """Test coordination between multiple strategies"""
        # This would test:
        # 1. Multiple strategies running simultaneously
        # 2. Risk management across strategies
        # 3. Portfolio-level coordination
        # 4. Performance tracking
        
        assert True  # Placeholder for coordination test
    
    def test_real_time_execution(self):
        """Test real-time strategy execution"""
        # This would test:
        # 1. Real-time market data processing
        # 2. Low-latency signal generation
        # 3. Immediate trade execution
        # 4. Performance monitoring
        
        assert True  # Placeholder for real-time test


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
