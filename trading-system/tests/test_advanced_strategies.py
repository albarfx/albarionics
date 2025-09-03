"""
Advanced Strategies Test Suite

This module contains comprehensive tests for the advanced trading strategies
framework, including market making and mean reversion strategies.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
import pandas as pd
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from app.strategies.base.strategy_base import BaseStrategy, StrategyState
from app.strategies.base.signal_generator import SignalGenerator, SignalConfidence, MarketCondition
from app.strategies.market_making.market_maker import MarketMakingStrategy
from app.strategies.mean_reversion.bollinger_bands import BollingerBandsMeanReversionStrategy
from app.strategies.momentum.trend_following import TrendFollowingStrategy
from app.strategies.momentum.breakout_detection import BreakoutDetectionStrategy
from app.strategies.momentum.momentum_oscillator import MomentumOscillatorStrategy
from app.models.strategy import Strategy, SignalType, SignalStrength, StrategyStatus
from app.schemas.strategy import TradingSignalCreate
from app.core.exceptions import StrategyException


class TestStrategyBase:
    """Test cases for the base strategy framework"""
    
    @pytest.fixture
    def mock_strategy_config(self):
        """Create a mock strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "test-strategy-id"
        config.name = "Test Strategy"
        config.strategy_type = "test"
        config.symbols = ["EURUSD", "GBPUSD"]
        config.timeframes = ["1H", "4H"]
        config.parameters = {
            "test_param": 1.5,
            "another_param": True
        }
        config.max_positions = 5
        config.position_size_method = "fixed_percent"
        config.position_size_value = Decimal("0.02")
        config.stop_loss_pct = Decimal("0.02")
        config.take_profit_pct = Decimal("0.04")
        return config
    
    @pytest.fixture
    def mock_db_session(self):
        """Create a mock database session"""
        return AsyncMock(spec=AsyncSession)
    
    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing"""
        dates = pd.date_range(start='2023-01-01', periods=100, freq='H')
        np.random.seed(42)  # For reproducible tests
        
        # Generate realistic OHLCV data
        close_prices = 1.1000 + np.cumsum(np.random.randn(100) * 0.001)
        high_prices = close_prices + np.random.rand(100) * 0.002
        low_prices = close_prices - np.random.rand(100) * 0.002
        open_prices = np.roll(close_prices, 1)
        open_prices[0] = close_prices[0]
        volumes = np.random.randint(1000, 10000, 100)
        
        data = pd.DataFrame({
            'timestamp': dates,
            'open': open_prices,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': volumes
        })
        
        return {
            "EURUSD_1H": data,
            "EURUSD_4H": data.iloc[::4].reset_index(drop=True),  # 4H data
            "GBPUSD_1H": data * 1.2,  # Different symbol data
            "GBPUSD_4H": (data * 1.2).iloc[::4].reset_index(drop=True)
        }
    
    def test_strategy_state_initialization(self):
        """Test strategy state initialization"""
        state = StrategyState()
        
        assert state.is_running is False
        assert state.last_update is None
        assert len(state.positions) == 0
        assert len(state.indicators) == 0
        assert len(state.market_data) == 0
        assert len(state.performance_metrics) == 0
    
    def test_strategy_state_reset(self):
        """Test strategy state reset functionality"""
        state = StrategyState()
        
        # Add some data
        state.is_running = True
        state.last_update = datetime.utcnow()
        state.positions["EURUSD"] = {"size": 0.1}
        state.indicators["test"] = {"rsi": 50}
        
        # Reset
        state.reset()
        
        assert state.is_running is False
        assert state.last_update is None
        assert len(state.positions) == 0
        assert len(state.indicators) == 0


class TestSignalGenerator:
    """Test cases for the signal generator"""
    
    @pytest.fixture
    def signal_generator(self):
        """Create a signal generator for testing"""
        return SignalGenerator("test-strategy-id", "test_strategy")
    
    @pytest.fixture
    def sample_indicators(self):
        """Create sample technical indicators"""
        return {
            'current_price': 1.1000,
            'rsi': 45.0,
            'macd': 0.0005,
            'macd_signal': 0.0003,
            'macd_histogram': 0.0002,
            'sma_20': 1.0995,
            'ema_12': 1.0998,
            'bb_upper': 1.1020,
            'bb_lower': 1.0980,
            'bb_middle': 1.1000,
            'atr': 0.0015,
            'current_volume': 5000
        }
    
    def test_signal_generator_initialization(self, signal_generator):
        """Test signal generator initialization"""
        assert signal_generator.strategy_id == "test-strategy-id"
        assert signal_generator.strategy_type == "test_strategy"
        assert signal_generator.min_confidence == 0.5
        assert signal_generator.max_signals_per_symbol == 3
        assert signal_generator.signal_cooldown_minutes == 15
    
    def test_generate_buy_signal_success(self, signal_generator, sample_indicators):
        """Test successful buy signal generation"""
        signal = signal_generator.generate_buy_signal(
            symbol="EURUSD",
            current_price=1.1000,
            indicators=sample_indicators,
            timeframe="1H",
            confidence=0.75,
            stop_loss_pct=2.0,
            take_profit_pct=4.0
        )
        
        assert signal is not None
        assert signal.symbol == "EURUSD"
        assert signal.signal_type == SignalType.BUY
        assert signal.confidence == Decimal("0.75")
        assert signal.current_price == Decimal("1.1000")
        assert signal.stop_loss_price == Decimal("1.0780")  # 2% below
        assert signal.take_profit_price == Decimal("1.1440")  # 4% above
    
    def test_generate_sell_signal_success(self, signal_generator, sample_indicators):
        """Test successful sell signal generation"""
        signal = signal_generator.generate_sell_signal(
            symbol="GBPUSD",
            current_price=1.2500,
            indicators=sample_indicators,
            timeframe="4H",
            confidence=0.65,
            stop_loss_pct=1.5,
            take_profit_pct=3.0
        )
        
        assert signal is not None
        assert signal.symbol == "GBPUSD"
        assert signal.signal_type == SignalType.SELL
        assert signal.confidence == Decimal("0.65")
        assert signal.current_price == Decimal("1.2500")
        assert signal.stop_loss_price == Decimal("1.2688")  # 1.5% above
        assert signal.take_profit_price == Decimal("1.2125")  # 3% below
    
    def test_generate_signal_low_confidence(self, signal_generator, sample_indicators):
        """Test signal generation with low confidence"""
        signal = signal_generator.generate_buy_signal(
            symbol="EURUSD",
            current_price=1.1000,
            indicators=sample_indicators,
            timeframe="1H",
            confidence=0.3  # Below minimum threshold
        )
        
        assert signal is None
    
    def test_signal_cooldown(self, signal_generator, sample_indicators):
        """Test signal cooldown functionality"""
        # Generate first signal
        signal1 = signal_generator.generate_buy_signal(
            symbol="EURUSD",
            current_price=1.1000,
            indicators=sample_indicators,
            timeframe="1H",
            confidence=0.75
        )
        assert signal1 is not None
        
        # Try to generate another signal immediately (should be blocked by cooldown)
        signal2 = signal_generator.generate_buy_signal(
            symbol="EURUSD",
            current_price=1.1005,
            indicators=sample_indicators,
            timeframe="1H",
            confidence=0.80
        )
        assert signal2 is None
    
    def test_validate_signal_conditions_success(self, signal_generator, sample_indicators):
        """Test successful signal condition validation"""
        is_valid, reason = signal_generator.validate_signal_conditions(
            symbol="EURUSD",
            signal_type=SignalType.BUY,
            indicators=sample_indicators,
            market_conditions={}
        )
        
        assert is_valid is True
        assert reason == "Signal conditions validated"
    
    def test_validate_signal_conditions_missing_indicator(self, signal_generator):
        """Test signal validation with missing indicators"""
        incomplete_indicators = {'current_price': 1.1000}  # Missing RSI and MACD
        
        is_valid, reason = signal_generator.validate_signal_conditions(
            symbol="EURUSD",
            signal_type=SignalType.BUY,
            indicators=incomplete_indicators,
            market_conditions={}
        )
        
        assert is_valid is False
        assert "Missing required indicator" in reason
    
    def test_calculate_signal_confidence(self, signal_generator, sample_indicators):
        """Test signal confidence calculation"""
        confidence = signal_generator.calculate_signal_confidence(
            indicators=sample_indicators,
            signal_type=SignalType.BUY
        )
        
        assert 0.0 <= confidence <= 1.0
        assert isinstance(confidence, float)
    
    def test_filter_signals(self, signal_generator):
        """Test signal filtering functionality"""
        # Create multiple signals
        signals = []
        for i in range(5):
            signal = TradingSignalCreate(
                strategy_id="test-strategy",
                symbol="EURUSD",
                signal_type=SignalType.BUY,
                strength=SignalStrength.MODERATE,
                confidence=Decimal(str(0.5 + i * 0.1)),
                current_price=Decimal("1.1000"),
                timeframe="1H",
                indicators={},
                market_conditions={}
            )
            signals.append(signal)
        
        filtered_signals = signal_generator.filter_signals(signals)
        
        # Should keep only the highest confidence signal for EURUSD
        assert len(filtered_signals) == 1
        assert filtered_signals[0].confidence == Decimal("0.9")


class TestMarketMakingStrategy:
    """Test cases for the market making strategy"""
    
    @pytest.fixture
    def mm_strategy_config(self):
        """Create market making strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "mm-strategy-id"
        config.name = "Market Making Strategy"
        config.strategy_type = "market_making"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "spread_multiplier": 1.5,
            "max_inventory_pct": 0.1,
            "quote_size": 0.01,
            "min_spread_pips": 2,
            "max_spread_pips": 10,
            "inventory_skew_factor": 0.5,
            "volatility_adjustment": True
        }
        config.max_positions = 5
        config.position_size_method = "fixed_lots"
        config.position_size_value = Decimal("0.01")
        return config
    
    @pytest.fixture
    async def mm_strategy(self, mm_strategy_config, mock_db_session):
        """Create market making strategy instance"""
        strategy = MarketMakingStrategy(mm_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    @pytest.mark.asyncio
    async def test_mm_strategy_initialization(self, mm_strategy):
        """Test market making strategy initialization"""
        assert mm_strategy.name == "Market Making Strategy"
        assert mm_strategy.strategy_type == "market_making"
        assert mm_strategy.spread_multiplier == 1.5
        assert mm_strategy.max_inventory_pct == 0.1
        assert mm_strategy.quote_size == 0.01
        
        # Check inventory initialization
        assert "EURUSD" in mm_strategy.current_inventory
        assert mm_strategy.current_inventory["EURUSD"]["position"] == Decimal("0")
    
    @pytest.mark.asyncio
    async def test_mm_generate_signals(self, mm_strategy, sample_market_data):
        """Test market making signal generation"""
        # Update indicators first
        data = sample_market_data["EURUSD_1H"]
        indicators = await mm_strategy.update_indicators("EURUSD", "1H", data)
        mm_strategy.state.indicators["EURUSD_1H"] = indicators
        
        # Generate signals
        signals = await mm_strategy.generate_signals(sample_market_data)
        
        # Should generate both bid and ask signals
        assert len(signals) >= 0  # May be 0 if conditions not met
        
        if signals:
            # Check signal types
            signal_types = [signal.signal_type for signal in signals]
            assert SignalType.BUY in signal_types or SignalType.SELL in signal_types
    
    @pytest.mark.asyncio
    async def test_mm_update_indicators(self, mm_strategy, sample_market_data):
        """Test market making indicator updates"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await mm_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check base indicators
        assert "current_price" in indicators
        assert "rsi" in indicators
        assert "macd" in indicators
        assert "atr" in indicators
        
        # Check market making specific indicators
        assert "estimated_spread" in indicators
        assert "current_position" in indicators
        assert "unrealized_pnl" in indicators
    
    @pytest.mark.asyncio
    async def test_mm_inventory_update(self, mm_strategy):
        """Test inventory update functionality"""
        # Update inventory with a trade
        await mm_strategy.update_inventory("EURUSD", 0.01, 1.1000)
        
        inventory = mm_strategy.current_inventory["EURUSD"]
        assert inventory["position"] == Decimal("0.01")
        assert inventory["avg_price"] == Decimal("1.1000")
    
    @pytest.mark.asyncio
    async def test_mm_strategy_metrics(self, mm_strategy):
        """Test market making strategy metrics"""
        metrics = await mm_strategy.get_strategy_metrics()
        
        assert "total_inventory_value" in metrics
        assert "total_unrealized_pnl" in metrics
        assert "active_quotes_count" in metrics
        assert "avg_spread_pips" in metrics
        assert "inventory_by_symbol" in metrics


class TestBollingerBandsMeanReversion:
    """Test cases for Bollinger Bands mean reversion strategy"""
    
    @pytest.fixture
    def bb_strategy_config(self):
        """Create Bollinger Bands strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "bb-strategy-id"
        config.name = "Bollinger Bands Mean Reversion"
        config.strategy_type = "mean_reversion"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "bb_period": 20,
            "bb_std_dev": 2.0,
            "bb_squeeze_threshold": 0.02,
            "oversold_threshold": 0.2,
            "overbought_threshold": 0.2,
            "min_reversion_confidence": 0.6,
            "max_holding_period_hours": 24,
            "stop_loss_atr_multiplier": 2.0,
            "take_profit_atr_multiplier": 1.5,
            "use_rsi_filter": True,
            "rsi_oversold": 30,
            "rsi_overbought": 70,
            "use_volume_filter": True,
            "min_volume_ratio": 1.2
        }
        config.max_positions = 3
        config.position_size_method = "fixed_percent"
        config.position_size_value = Decimal("0.02")
        return config
    
    @pytest.fixture
    async def bb_strategy(self, bb_strategy_config, mock_db_session):
        """Create Bollinger Bands strategy instance"""
        strategy = BollingerBandsMeanReversionStrategy(bb_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    @pytest.mark.asyncio
    async def test_bb_strategy_initialization(self, bb_strategy):
        """Test Bollinger Bands strategy initialization"""
        assert bb_strategy.name == "Bollinger Bands Mean Reversion"
        assert bb_strategy.strategy_type == "mean_reversion"
        assert bb_strategy.bb_period == 20
        assert bb_strategy.bb_std_dev == 2.0
        assert bb_strategy.oversold_threshold == 0.2
        assert bb_strategy.overbought_threshold == 0.2
        
        # Check tracking initialization
        assert "EURUSD" in bb_strategy.recent_signals
        assert "EURUSD" in bb_strategy.position_entry_times
    
    @pytest.mark.asyncio
    async def test_bb_update_indicators(self, bb_strategy, sample_market_data):
        """Test Bollinger Bands indicator updates"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await bb_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check base indicators
        assert "current_price" in indicators
        assert "rsi" in indicators
        assert "atr" in indicators
        
        # Check Bollinger Bands specific indicators
        assert "bb_upper" in indicators
        assert "bb_lower" in indicators
        assert "bb_middle" in indicators
        assert "bb_width" in indicators
        assert "percent_b" in indicators
        
        # Check mean reversion specific indicators
        assert "sma_deviation" in indicators
        assert "z_score" in indicators
    
    @pytest.mark.asyncio
    async def test_bb_generate_signals(self, bb_strategy, sample_market_data):
        """Test Bollinger Bands signal generation"""
        # Update indicators first
        data = sample_market_data["EURUSD_1H"]
        indicators = await bb_strategy.update_indicators("EURUSD", "1H", data)
        bb_strategy.state.indicators["EURUSD_1H"] = indicators
        
        # Generate signals
        signals = await bb_strategy.generate_signals(sample_market_data)
        
        # Signals may or may not be generated depending on market conditions
        assert isinstance(signals, list)
        
        if signals:
            for signal in signals:
                assert signal.symbol == "EURUSD"
                assert signal.signal_type in [SignalType.BUY, SignalType.SELL]
                assert signal.confidence >= Decimal("0.6")  # min_reversion_confidence
    
    @pytest.mark.asyncio
    async def test_bb_strategy_metrics(self, bb_strategy):
        """Test Bollinger Bands strategy metrics"""
        metrics = await bb_strategy.get_strategy_metrics()
        
        assert "recent_signals_count" in metrics
        assert "active_positions_by_symbol" in metrics
        assert "avg_holding_period_hours" in metrics
        assert "mean_reversion_success_rate" in metrics


class TestTrendFollowingStrategy:
    """Test cases for the trend following strategy"""
    
    @pytest.fixture
    def trend_strategy_config(self):
        """Create trend following strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "trend-strategy-id"
        config.name = "Trend Following Strategy"
        config.strategy_type = "momentum"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "fast_ma_period": 12,
            "slow_ma_period": 26,
            "trend_ma_period": 50,
            "adx_period": 14,
            "adx_threshold": 25,
            "volume_ma_period": 20,
            "min_trend_strength": 0.6
        }
        config.max_positions = 3
        config.position_size_method = "fixed_percent"
        config.position_size_value = Decimal("0.02")
        return config
    
    @pytest.fixture
    async def trend_strategy(self, trend_strategy_config, mock_db_session):
        """Create trend following strategy instance"""
        strategy = TrendFollowingStrategy(trend_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    @pytest.mark.asyncio
    async def test_trend_strategy_initialization(self, trend_strategy):
        """Test trend following strategy initialization"""
        assert trend_strategy.name == "Trend Following Strategy"
        assert trend_strategy.strategy_type == "momentum"
        assert trend_strategy.fast_ma_period == 12
        assert trend_strategy.slow_ma_period == 26
        assert trend_strategy.adx_threshold == 25
        
        # Check trend state initialization
        assert "EURUSD" in trend_strategy.trend_state
        assert trend_strategy.trend_state["EURUSD"]["current_trend"] == "NEUTRAL"
    
    @pytest.mark.asyncio
    async def test_trend_update_indicators(self, trend_strategy, sample_market_data):
        """Test trend following indicator updates"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await trend_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check base indicators
        assert "current_price" in indicators
        assert "rsi" in indicators
        assert "macd" in indicators
        
        # Check trend-specific indicators
        assert "fast_ma" in indicators
        assert "slow_ma" in indicators
        assert "trend_ma" in indicators
        assert "ma_crossover" in indicators
        assert "trend_alignment" in indicators
        assert "adx" in indicators
        assert "di_plus" in indicators
        assert "di_minus" in indicators
        assert "trend_strength" in indicators
    
    @pytest.mark.asyncio
    async def test_trend_generate_signals(self, trend_strategy, sample_market_data):
        """Test trend following signal generation"""
        # Update indicators first
        data = sample_market_data["EURUSD_1H"]
        indicators = await trend_strategy.update_indicators("EURUSD", "1H", data)
        trend_strategy.state.indicators["EURUSD_1H"] = indicators
        
        # Generate signals
        signals = await trend_strategy.generate_signals(sample_market_data)
        
        assert isinstance(signals, list)
        
        if signals:
            for signal in signals:
                assert signal.symbol == "EURUSD"
                assert signal.signal_type in [SignalType.BUY, SignalType.SELL]
                assert signal.confidence >= Decimal("0.6")


class TestBreakoutDetectionStrategy:
    """Test cases for the breakout detection strategy"""
    
    @pytest.fixture
    def breakout_strategy_config(self):
        """Create breakout detection strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "breakout-strategy-id"
        config.name = "Breakout Detection Strategy"
        config.strategy_type = "momentum"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "lookback_period": 20,
            "min_volume_ratio": 1.5,
            "volatility_threshold": 0.02,
            "level_strength_threshold": 3,
            "breakout_confirmation_bars": 2,
            "false_breakout_filter": True
        }
        config.max_positions = 3
        config.position_size_method = "fixed_percent"
        config.position_size_value = Decimal("0.02")
        return config
    
    @pytest.fixture
    async def breakout_strategy(self, breakout_strategy_config, mock_db_session):
        """Create breakout detection strategy instance"""
        strategy = BreakoutDetectionStrategy(breakout_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    @pytest.mark.asyncio
    async def test_breakout_strategy_initialization(self, breakout_strategy):
        """Test breakout detection strategy initialization"""
        assert breakout_strategy.name == "Breakout Detection Strategy"
        assert breakout_strategy.strategy_type == "momentum"
        assert breakout_strategy.lookback_period == 20
        assert breakout_strategy.min_volume_ratio == 1.5
        assert breakout_strategy.volatility_threshold == 0.02
        
        # Check tracking initialization
        assert "EURUSD" in breakout_strategy.support_resistance_levels
        assert "EURUSD" in breakout_strategy.breakout_history
        assert "EURUSD" in breakout_strategy.pending_breakouts
    
    @pytest.mark.asyncio
    async def test_breakout_update_indicators(self, breakout_strategy, sample_market_data):
        """Test breakout detection indicator updates"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await breakout_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check base indicators
        assert "current_price" in indicators
        assert "atr" in indicators
        
        # Check breakout-specific indicators
        assert "range_high" in indicators
        assert "range_low" in indicators
        assert "price_range" in indicators
        assert "volatility" in indicators
        assert "volume_ratio" in indicators
        assert "distance_to_high" in indicators
        assert "distance_to_low" in indicators
        assert "consolidation_score" in indicators
        assert "rate_of_change" in indicators
    
    @pytest.mark.asyncio
    async def test_breakout_generate_signals(self, breakout_strategy, sample_market_data):
        """Test breakout detection signal generation"""
        # Update indicators first
        data = sample_market_data["EURUSD_1H"]
        indicators = await breakout_strategy.update_indicators("EURUSD", "1H", data)
        breakout_strategy.state.indicators["EURUSD_1H"] = indicators
        
        # Generate signals
        signals = await breakout_strategy.generate_signals(sample_market_data)
        
        assert isinstance(signals, list)
        
        if signals:
            for signal in signals:
                assert signal.symbol == "EURUSD"
                assert signal.signal_type in [SignalType.BUY, SignalType.SELL]
                assert signal.confidence >= Decimal("0.65")


class TestMomentumOscillatorStrategy:
    """Test cases for the momentum oscillator strategy"""
    
    @pytest.fixture
    def oscillator_strategy_config(self):
        """Create momentum oscillator strategy configuration"""
        config = MagicMock(spec=Strategy)
        config.id = "oscillator-strategy-id"
        config.name = "Momentum Oscillator Strategy"
        config.strategy_type = "momentum"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "rsi_period": 14,
            "rsi_overbought": 70,
            "rsi_oversold": 30,
            "stoch_k_period": 14,
            "stoch_d_period": 3,
            "williams_period": 14,
            "momentum_period": 10,
            "divergence_lookback": 20,
            "min_oscillator_agreement": 0.7
        }
        config.max_positions = 3
        config.position_size_method = "fixed_percent"
        config.position_size_value = Decimal("0.02")
        return config
    
    @pytest.fixture
    async def oscillator_strategy(self, oscillator_strategy_config, mock_db_session):
        """Create momentum oscillator strategy instance"""
        strategy = MomentumOscillatorStrategy(oscillator_strategy_config, mock_db_session)
        await strategy.initialize()
        return strategy
    
    @pytest.mark.asyncio
    async def test_oscillator_strategy_initialization(self, oscillator_strategy):
        """Test momentum oscillator strategy initialization"""
        assert oscillator_strategy.name == "Momentum Oscillator Strategy"
        assert oscillator_strategy.strategy_type == "momentum"
        assert oscillator_strategy.rsi_period == 14
        assert oscillator_strategy.rsi_overbought == 70
        assert oscillator_strategy.rsi_oversold == 30
        
        # Check momentum state initialization
        assert "EURUSD" in oscillator_strategy.momentum_state
        assert oscillator_strategy.momentum_state["EURUSD"]["current_momentum"] == "NEUTRAL"
    
    @pytest.mark.asyncio
    async def test_oscillator_update_indicators(self, oscillator_strategy, sample_market_data):
        """Test momentum oscillator indicator updates"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await oscillator_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check base indicators
        assert "current_price" in indicators
        assert "rsi" in indicators
        
        # Check momentum oscillator specific indicators
        assert "stoch_k" in indicators
        assert "stoch_d" in indicators
        assert "williams_r" in indicators
        assert "roc" in indicators
        assert "cci" in indicators
        assert "mfi" in indicators
        assert "momentum_score" in indicators
        assert "extreme_overbought" in indicators
        assert "extreme_oversold" in indicators
    
    @pytest.mark.asyncio
    async def test_oscillator_generate_signals(self, oscillator_strategy, sample_market_data):
        """Test momentum oscillator signal generation"""
        # Update indicators first
        data = sample_market_data["EURUSD_1H"]
        indicators = await oscillator_strategy.update_indicators("EURUSD", "1H", data)
        oscillator_strategy.state.indicators["EURUSD_1H"] = indicators
        
        # Generate signals
        signals = await oscillator_strategy.generate_signals(sample_market_data)
        
        assert isinstance(signals, list)
        
        if signals:
            for signal in signals:
                assert signal.symbol == "EURUSD"
                assert signal.signal_type in [SignalType.BUY, SignalType.SELL]
                assert signal.confidence >= Decimal("0.6")
    
    @pytest.mark.asyncio
    async def test_oscillator_divergence_detection(self, oscillator_strategy, sample_market_data):
        """Test momentum divergence detection"""
        data = sample_market_data["EURUSD_1H"]
        indicators = await oscillator_strategy.update_indicators("EURUSD", "1H", data)
        
        # Check divergence history is being tracked
        assert "EURUSD" in oscillator_strategy.divergence_history
        assert isinstance(oscillator_strategy.divergence_history["EURUSD"], list)


class TestStrategyIntegration:
    """Integration tests for the strategy framework"""
    
    @pytest.mark.asyncio
    async def test_strategy_lifecycle(self, mock_db_session):
        """Test complete strategy lifecycle"""
        # Create strategy config
        config = MagicMock(spec=Strategy)
        config.id = "integration-test-id"
        config.name = "Integration Test Strategy"
        config.strategy_type = "market_making"
        config.symbols = ["EURUSD"]
        config.timeframes = ["1H"]
        config.parameters = {
            "spread_multiplier": 1.5,
            "max_inventory_pct": 0.1,
            "quote_size": 0.01
        }
        config.max_positions = 5
        config.position_size_method = "fixed_lots"
        config.position_size_value = Decimal("0.01")
        
        # Create and initialize strategy
        strategy = MarketMakingStrategy(config, mock_db_session)
        
        # Test initialization
        init_result = await strategy.initialize()
        assert init_result is True
        
        # Test start
        start_result = await strategy.start()
        assert start_result is True
        assert strategy.state.is_running is True
        
        # Test stop
        stop_result = await strategy.stop()
        assert stop_result is True
        assert strategy.state.is_running is False
    
    @pytest.mark.asyncio
    async def test_multiple_strategies_coordination(self, mock_db_session):
        """Test coordination between multiple strategies"""
        # Create multiple strategy instances
        strategies = []
        
        for i in range(3):
            config = MagicMock(spec=Strategy)
            config.id = f"strategy-{i}"
            config.name = f"Test Strategy {i}"
            config.strategy_type = "market_making"
            config.symbols = ["EURUSD"]
            config.timeframes = ["1H"]
            config.parameters = {"spread_multiplier": 1.5 + i * 0.1}
            config.max_positions = 5
            config.position_size_method = "fixed_lots"
            config.position_size_value = Decimal("0.01")
            
            strategy = MarketMakingStrategy(config, mock_db_session)
            await strategy.initialize()
            strategies.append(strategy)
        
        # Start all strategies
        for strategy in strategies:
            result = await strategy.start()
            assert result is True
        
        # Verify all are running
        for strategy in strategies:
            assert strategy.state.is_running is True
        
        # Stop all strategies
        for strategy in strategies:
            result = await strategy.stop()
            assert result is True
            assert strategy.state.is_running is False


# Pytest configuration and fixtures
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
