"""
Strategy Executor

This module orchestrates strategy execution, signal processing, and trade creation.
It connects strategy signals to the trading service for actual trade execution.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Type
from uuid import UUID
import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.strategies.base.strategy_base import BaseStrategy
from app.strategies.base.ml_enhanced_strategy import MLEnhancedStrategy
from app.strategies.momentum.trend_following import TrendFollowingStrategy
from app.strategies.market_making.market_maker import MarketMakingStrategy
from app.strategies.mean_reversion.enhanced_mean_reversion import EnhancedMeanReversionStrategy
from app.services.trading_service import TradingService
from app.services.risk_service import RiskService
from app.services.market_data_service import MarketDataService
from app.models.strategy import Strategy, TradingSignal, SignalType
from app.schemas.strategy import TradingSignalCreate
from app.schemas.trading import TradeCreate
from app.core.exceptions import StrategyException, ValidationException

logger = logging.getLogger(__name__)


class StrategyExecutor:
    """
    Strategy Execution Engine
    
    Orchestrates the execution of multiple trading strategies, processes signals,
    validates trades through risk management, and executes trades through the
    trading service.
    
    Features:
    - Multi-strategy execution and coordination
    - Real-time signal processing and validation
    - Risk management integration
    - Trade execution through trading service
    - Performance monitoring and reporting
    - Error handling and recovery
    """
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self.trading_service = TradingService()
        self.risk_service = RiskService(db_session)
        self.market_data_service = MarketDataService(db_session)
        
        # Initialize logger immediately
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        
        # Strategy registry
        self.strategy_registry: Dict[str, Type[BaseStrategy]] = {
            'trend_following': TrendFollowingStrategy,
            'market_making': MarketMakingStrategy,
            'enhanced_mean_reversion': EnhancedMeanReversionStrategy,
            'mean_reversion': EnhancedMeanReversionStrategy,  # Alias for compatibility
        }
        
        # Active strategies
        self.active_strategies: Dict[UUID, BaseStrategy] = {}
        
        # Execution state
        self.is_running = False
        self.execution_stats = {
            'signals_processed': 0,
            'trades_executed': 0,
            'trades_rejected': 0,
            'errors_encountered': 0,
            'last_execution_time': None
        }
        
        # Configuration
        self.execution_interval = 5.0  # seconds
        self.max_concurrent_trades = 10
        self.risk_check_enabled = True
        
    async def initialize(self) -> bool:
        """Initialize the strategy executor"""
        try:
            self.logger.info("Initializing Strategy Executor")
            
            # Initialize services
            # Services are already initialized in constructor
            
            self.logger.info("Strategy Executor initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Error initializing strategy executor: {str(e)}")
            return False
    
    async def register_strategy(self, strategy_config: Strategy) -> bool:
        """Register and initialize a new strategy"""
        try:
            strategy_type = strategy_config.strategy_type
            
            self.logger.info(f"Attempting to register strategy: {strategy_config.name} ({strategy_type})")
            
            if strategy_type not in self.strategy_registry:
                raise StrategyException(f"Unknown strategy type: {strategy_type}")
            
            # Create strategy instance
            strategy_class = self.strategy_registry[strategy_type]
            self.logger.info(f"Creating strategy instance of type: {strategy_class.__name__}")
            
            try:
                strategy_instance = strategy_class(strategy_config, self.db)
                self.logger.info(f"Strategy instance created successfully")
            except Exception as e:
                self.logger.error(f"Error creating strategy instance: {str(e)}")
                raise StrategyException(f"Failed to create strategy instance: {str(e)}")
            
            # Initialize strategy
            self.logger.info(f"Initializing strategy: {strategy_config.name}")
            try:
                if not await strategy_instance.initialize():
                    raise StrategyException(f"Strategy initialization returned False: {strategy_config.name}")
                self.logger.info(f"Strategy initialized successfully: {strategy_config.name}")
            except Exception as e:
                self.logger.error(f"Error during strategy initialization: {str(e)}")
                raise StrategyException(f"Failed to initialize strategy: {str(e)}")
            
            # Register strategy
            self.active_strategies[strategy_config.id] = strategy_instance
            
            self.logger.info(f"Successfully registered strategy: {strategy_config.name} ({strategy_type})")
            return True
            
        except Exception as e:
            self.logger.error(f"Error registering strategy {strategy_config.name}: {str(e)}")
            return False
    
    async def unregister_strategy(self, strategy_id: UUID) -> bool:
        """Unregister a strategy"""
        try:
            if strategy_id not in self.active_strategies:
                self.logger.warning(f"Strategy {strategy_id} not found for unregistration")
                return False
            
            strategy = self.active_strategies[strategy_id]
            
            # Stop strategy if running
            await strategy.stop()
            
            # Remove from active strategies
            del self.active_strategies[strategy_id]
            
            self.logger.info(f"Unregistered strategy: {strategy.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error unregistering strategy {strategy_id}: {str(e)}")
            return False
    
    async def start_execution(self) -> bool:
        """Start strategy execution loop"""
        try:
            if self.is_running:
                self.logger.warning("Strategy executor is already running")
                return True
            
            if not self.active_strategies:
                self.logger.warning("No active strategies to execute")
                return False
            
            self.is_running = True
            
            # Start all strategies
            for strategy in self.active_strategies.values():
                await strategy.start()
            
            self.logger.info(f"Started strategy execution with {len(self.active_strategies)} strategies")
            
            # Start execution loop
            asyncio.create_task(self._execution_loop())
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error starting strategy execution: {str(e)}")
            self.is_running = False
            return False
    
    async def stop_execution(self) -> bool:
        """Stop strategy execution"""
        try:
            if not self.is_running:
                self.logger.warning("Strategy executor is not running")
                return True
            
            self.is_running = False
            
            # Stop all strategies
            for strategy in self.active_strategies.values():
                await strategy.stop()
            
            self.logger.info("Stopped strategy execution")
            return True
            
        except Exception as e:
            self.logger.error(f"Error stopping strategy execution: {str(e)}")
            return False
    
    async def _execution_loop(self) -> None:
        """Main execution loop"""
        while self.is_running:
            try:
                start_time = datetime.utcnow()
                
                # Get market data for all symbols
                market_data = await self._get_market_data()
                
                if market_data:
                    # Process all strategies
                    await self._process_strategies(market_data)
                
                # Update execution stats
                self.execution_stats['last_execution_time'] = datetime.utcnow()
                
                # Calculate sleep time to maintain interval
                execution_time = (datetime.utcnow() - start_time).total_seconds()
                sleep_time = max(0, self.execution_interval - execution_time)
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                
            except Exception as e:
                self.logger.error(f"Error in execution loop: {str(e)}")
                self.execution_stats['errors_encountered'] += 1
                await asyncio.sleep(self.execution_interval)
    
    async def _get_market_data(self) -> Dict[str, Any]:
        """Get market data for all active symbols"""
        try:
            market_data = {}
            
            # Get all unique symbols from active strategies
            all_symbols = set()
            all_timeframes = set()
            
            for strategy in self.active_strategies.values():
                all_symbols.update(strategy.symbols)
                all_timeframes.update(strategy.timeframes)
            
            # Fetch market data for each symbol/timeframe combination
            for symbol in all_symbols:
                for timeframe in all_timeframes:
                    try:
                        # Get OHLCV data (simplified - would use actual market data service)
                        data = await self._fetch_ohlcv_data(symbol, timeframe)
                        if data is not None:
                            key = f"{symbol}_{timeframe}"
                            market_data[key] = data
                    except Exception as e:
                        self.logger.warning(f"Failed to fetch data for {symbol}_{timeframe}: {str(e)}")
            
            return market_data
            
        except Exception as e:
            self.logger.error(f"Error getting market data: {str(e)}")
            return {}
    
    async def _fetch_ohlcv_data(self, symbol: str, timeframe: str) -> Optional[Any]:
        """Fetch OHLCV data for symbol/timeframe (placeholder implementation)"""
        try:
            # This would integrate with the actual market data service
            # For now, return None to indicate no data available
            # In a real implementation, this would fetch from the market data service
            return None
            
        except Exception as e:
            self.logger.error(f"Error fetching OHLCV data for {symbol}_{timeframe}: {str(e)}")
            return None
    
    async def _process_strategies(self, market_data: Dict[str, Any]) -> None:
        """Process all active strategies with market data"""
        try:
            # Process strategies concurrently
            tasks = []
            for strategy in self.active_strategies.values():
                task = asyncio.create_task(self._process_single_strategy(strategy, market_data))
                tasks.append(task)
            
            # Wait for all strategies to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    strategy_name = list(self.active_strategies.values())[i].name
                    self.logger.error(f"Error processing strategy {strategy_name}: {str(result)}")
                    self.execution_stats['errors_encountered'] += 1
            
        except Exception as e:
            self.logger.error(f"Error processing strategies: {str(e)}")
    
    async def _process_single_strategy(self, strategy: BaseStrategy, market_data: Dict[str, Any]) -> None:
        """Process a single strategy"""
        try:
            # Generate signals from strategy
            signals = await strategy.process_market_data(market_data)
            
            if not signals:
                return
            
            self.logger.debug(f"Strategy {strategy.name} generated {len(signals)} signals")
            
            # Process each signal
            for signal in signals:
                await self._process_signal(strategy, signal)
            
        except Exception as e:
            self.logger.error(f"Error processing strategy {strategy.name}: {str(e)}")
            raise
    
    async def _process_signal(self, strategy: BaseStrategy, signal: TradingSignalCreate) -> None:
        """Process a trading signal"""
        try:
            self.execution_stats['signals_processed'] += 1
            
            # Validate signal
            if not await strategy.validate_signal(signal):
                self.logger.debug(f"Signal validation failed for {signal.symbol}")
                return
            
            # Risk management check
            if self.risk_check_enabled:
                if not await self._validate_risk(signal):
                    self.logger.info(f"Risk validation failed for {signal.symbol} {signal.signal_type}")
                    self.execution_stats['trades_rejected'] += 1
                    return
            
            # Convert signal to trade
            trade_request = await self._signal_to_trade(strategy, signal)
            if not trade_request:
                return
            
            # Execute trade
            success = await self._execute_trade(trade_request)
            
            if success:
                self.execution_stats['trades_executed'] += 1
                self.logger.info(f"Executed trade: {signal.symbol} {signal.signal_type}")
                
                # Update strategy state if applicable
                await self._update_strategy_state(strategy, signal, success=True)
            else:
                self.execution_stats['trades_rejected'] += 1
                await self._update_strategy_state(strategy, signal, success=False)
            
        except Exception as e:
            self.logger.error(f"Error processing signal: {str(e)}")
            self.execution_stats['errors_encountered'] += 1
    
    async def _validate_risk(self, signal: TradingSignalCreate) -> bool:
        """Validate signal against risk management rules"""
        try:
            # Check portfolio-level risk limits
            # This would integrate with the risk service
            
            # For now, implement basic checks
            
            # Check maximum concurrent trades
            if self.execution_stats['trades_executed'] >= self.max_concurrent_trades:
                return False
            
            # Additional risk checks would go here
            # - Position size limits
            # - Correlation limits
            # - Drawdown limits
            # - Volatility limits
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating risk: {str(e)}")
            return False
    
    async def _signal_to_trade(self, strategy: BaseStrategy, signal: TradingSignalCreate) -> Optional[TradeCreate]:
        """Convert trading signal to trade request"""
        try:
            # Calculate position size
            position_size = await strategy.calculate_position_size(signal.symbol, signal)
            
            # Determine order type based on signal
            order_type = 'buy' if signal.signal_type == SignalType.BUY else 'sell'
            
            # Create trade request
            trade_request = TradeCreate(
                account_id="default_account",  # Would be determined by strategy configuration
                symbol=signal.symbol,
                order_type=order_type,
                volume=position_size,
                open_price=signal.current_price
            )
            
            return trade_request
            
        except Exception as e:
            self.logger.error(f"Error converting signal to trade: {str(e)}")
            return None
    
    async def _execute_trade(self, trade_request: TradeCreate) -> bool:
        """Execute trade through trading service"""
        try:
            # Execute trade
            trade = await self.trading_service.create_trade(self.db, trade_request)
            
            if trade:
                self.logger.info(f"Trade executed successfully: {trade.trade_id}")
                return True
            else:
                self.logger.error("Trade execution failed")
                return False
            
        except Exception as e:
            self.logger.error(f"Error executing trade: {str(e)}")
            return False
    
    async def _update_strategy_state(self, strategy: BaseStrategy, signal: TradingSignalCreate, success: bool) -> None:
        """Update strategy state after trade execution"""
        try:
            # Update strategy-specific state
            if hasattr(strategy, 'update_inventory') and success:
                # For market making strategies
                if isinstance(strategy, MarketMakingStrategy):
                    volume = float(signal.current_price)  # Simplified
                    side = 'BUY' if signal.signal_type == SignalType.BUY else 'SELL'
                    strategy.update_inventory(signal.symbol, volume, side)
            
            if hasattr(strategy, 'update_position_status'):
                # For mean reversion strategies
                if isinstance(strategy, EnhancedMeanReversionStrategy):
                    pos_type = signal.signal_type if success else None
                    strategy.update_position_status(signal.symbol, pos_type)
            
        except Exception as e:
            self.logger.error(f"Error updating strategy state: {str(e)}")
    
    async def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status"""
        try:
            strategy_statuses = {}
            for strategy_id, strategy in self.active_strategies.items():
                strategy_statuses[str(strategy_id)] = await strategy.get_strategy_status()
            
            return {
                'is_running': self.is_running,
                'active_strategies': len(self.active_strategies),
                'execution_stats': self.execution_stats,
                'strategy_statuses': strategy_statuses,
                'configuration': {
                    'execution_interval': self.execution_interval,
                    'max_concurrent_trades': self.max_concurrent_trades,
                    'risk_check_enabled': self.risk_check_enabled
                }
            }
            
        except Exception as e:
            self.logger.error(f"Error getting execution status: {str(e)}")
            return {'error': str(e)}
    
    async def update_configuration(self, config: Dict[str, Any]) -> bool:
        """Update executor configuration"""
        try:
            if 'execution_interval' in config:
                self.execution_interval = float(config['execution_interval'])
            
            if 'max_concurrent_trades' in config:
                self.max_concurrent_trades = int(config['max_concurrent_trades'])
            
            if 'risk_check_enabled' in config:
                self.risk_check_enabled = bool(config['risk_check_enabled'])
            
            self.logger.info("Updated executor configuration")
            return True
            
        except Exception as e:
            self.logger.error(f"Error updating configuration: {str(e)}")
            return False
    
    def get_strategy_registry(self) -> Dict[str, str]:
        """Get available strategy types"""
        return {
            strategy_type: strategy_class.__name__ 
            for strategy_type, strategy_class in self.strategy_registry.items()
        }
    
    async def emergency_stop(self) -> bool:
        """Emergency stop all strategy execution"""
        try:
            self.logger.warning("Emergency stop initiated")
            
            # Stop execution immediately
            self.is_running = False
            
            # Stop all strategies
            for strategy in self.active_strategies.values():
                try:
                    await strategy.stop()
                except Exception as e:
                    self.logger.error(f"Error stopping strategy {strategy.name}: {str(e)}")
            
            # Clear active strategies
            self.active_strategies.clear()
            
            self.logger.warning("Emergency stop completed")
            return True
            
        except Exception as e:
            self.logger.error(f"Error during emergency stop: {str(e)}")
            return False
