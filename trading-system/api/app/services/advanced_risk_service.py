"""
Advanced Risk Management Service

Provides institutional-grade risk analytics including:
- Value at Risk (VaR) calculations with multiple methodologies
- Correlation analysis and matrix calculations
- Stress testing and scenario analysis
- Portfolio risk metrics and analytics
- Component VaR and risk attribution analysis
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple, Any
from uuid import UUID, uuid4

import numpy as np
import pandas as pd
from scipy import stats
from scipy.linalg import eigh
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.advanced_risk import (
    VaRCalculation, ComponentVaR, CorrelationMatrix, CorrelationChange,
    StressTest, StressTestResult, RiskScenario, PortfolioRiskMetrics,
    VaRMethod, RiskHorizon
)
from app.schemas.advanced_risk import StressTestTypeEnum, RiskHorizonEnum
from app.models.trading import Position
from app.models.market_data import TickData, OHLCVData
from app.schemas.advanced_risk import (
    VaRCalculationCreate, ComponentVaRResponse, CorrelationMatrixCreate,
    StressTestCreate, RiskScenarioCreate, PortfolioRiskMetricsResponse,
    RiskDashboard, BatchVaRRequest, BatchProcessingStatus
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class AdvancedRiskService(BaseService[VaRCalculation, VaRCalculationCreate, VaRCalculationCreate]):
    """Advanced Risk Management Service with institutional-grade analytics"""

    def __init__(self, db: AsyncSession):
        super().__init__(VaRCalculation, db)
        self._price_cache: Dict[str, List[Decimal]] = {}
        self._correlation_cache: Dict[str, np.ndarray] = {}
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=5)

    async def calculate_var(
        self,
        account_id: UUID,
        method: VaRMethod,
        confidence_level: float = 0.95,
        horizon_days: int = 1,
        lookback_days: int = 252,
        symbols: Optional[List[str]] = None
    ) -> VaRCalculation:
        """
        Calculate Value at Risk using specified methodology
        
        Args:
            account_id: Account identifier
            method: VaR calculation method
            confidence_level: Confidence level (0.90, 0.95, 0.99)
            horizon_days: Risk horizon in days
            lookback_days: Historical data lookback period
            symbols: Optional list of symbols to include
            
        Returns:
            VaRCalculation object with results
        """
        try:
            # Get portfolio positions
            positions = await self._get_portfolio_positions(account_id, symbols)
            if not positions:
                raise ValueError("No positions found for VaR calculation")

            # Get historical price data
            price_data = await self._get_historical_prices(
                [pos.symbol for pos in positions],
                lookback_days
            )

            # Calculate returns
            returns_data = self._calculate_returns(price_data)
            
            # Calculate portfolio returns
            portfolio_returns = await self._calculate_portfolio_returns(
                positions, returns_data
            )

            # Calculate VaR based on method
            if method == VaRMethod.HISTORICAL:
                var_value = self._calculate_historical_var(
                    portfolio_returns, confidence_level, horizon_days
                )
                expected_shortfall = self._calculate_expected_shortfall(
                    portfolio_returns, confidence_level, horizon_days
                )
            elif method == VaRMethod.MONTE_CARLO:
                var_value, expected_shortfall = await self._calculate_monte_carlo_var(
                    positions, returns_data, confidence_level, horizon_days
                )
            elif method == VaRMethod.PARAMETRIC:
                var_value = self._calculate_parametric_var(
                    portfolio_returns, confidence_level, horizon_days
                )
                expected_shortfall = self._calculate_parametric_es(
                    portfolio_returns, confidence_level, horizon_days
                )
            elif method == VaRMethod.CORNISH_FISHER:
                var_value = self._calculate_cornish_fisher_var(
                    portfolio_returns, confidence_level, horizon_days
                )
                expected_shortfall = self._calculate_expected_shortfall(
                    portfolio_returns, confidence_level, horizon_days
                )
            else:
                raise ValueError(f"Unsupported VaR method: {method}")

            # Calculate validation metrics
            validation_metrics = self._calculate_validation_metrics(
                portfolio_returns, var_value, confidence_level
            )

            # Create VaR calculation record
            var_calc = VaRCalculation(
                id=uuid4(),
                account_id=account_id,
                method=method,
                confidence_level=Decimal(str(confidence_level)),
                horizon_days=horizon_days,
                lookback_days=lookback_days,
                var_value=Decimal(str(var_value)),
                expected_shortfall=Decimal(str(expected_shortfall)) if expected_shortfall else None,
                portfolio_value=sum(pos.market_value for pos in positions),
                validation_metrics=validation_metrics,
                calculation_timestamp=datetime.utcnow()
            )

            self.db.add(var_calc)
            await self.db.commit()
            await self.db.refresh(var_calc)

            logger.info(f"VaR calculated: {method.value}, VaR={var_value:.2f}, ES={expected_shortfall:.2f}")
            return var_calc

        except Exception as e:
            logger.error(f"VaR calculation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def calculate_component_var(
        self,
        var_calculation_id: UUID
    ) -> List[ComponentVaR]:
        """
        Calculate Component VaR for risk attribution analysis
        
        Args:
            var_calculation_id: VaR calculation to decompose
            
        Returns:
            List of ComponentVaR objects
        """
        try:
            # Get VaR calculation
            var_calc = await self.db.get(VaRCalculation, var_calculation_id)
            if not var_calc:
                raise ValueError("VaR calculation not found")

            # Get portfolio positions
            positions = await self._get_portfolio_positions(var_calc.account_id)
            
            # Get historical data for component VaR calculation
            price_data = await self._get_historical_prices(
                [pos.symbol for pos in positions],
                var_calc.lookback_days
            )
            
            returns_data = self._calculate_returns(price_data)
            
            # Calculate covariance matrix
            symbols = list(returns_data.keys())
            returns_matrix = np.array([returns_data[symbol] for symbol in symbols]).T
            cov_matrix = np.cov(returns_matrix.T)
            
            # Calculate portfolio weights
            total_value = sum(pos.market_value for pos in positions)
            weights = np.array([
                float(pos.market_value / total_value) 
                for pos in positions
            ])
            
            # Calculate marginal VaR and component VaR
            portfolio_var = float(var_calc.var_value)
            portfolio_std = np.sqrt(np.dot(weights, np.dot(cov_matrix, weights)))
            
            component_vars = []
            for i, position in enumerate(positions):
                # Marginal VaR calculation
                marginal_var = (np.dot(cov_matrix[i], weights) / portfolio_std) * portfolio_var
                
                # Component VaR
                component_var_value = weights[i] * marginal_var
                
                # Risk contribution percentage
                risk_contribution = (component_var_value / portfolio_var) * 100 if portfolio_var != 0 else 0
                
                component_var = ComponentVaR(
                    id=uuid4(),
                    var_calculation_id=var_calculation_id,
                    symbol=position.symbol,
                    position_value=position.market_value,
                    weight=Decimal(str(weights[i])),
                    marginal_var=Decimal(str(marginal_var)),
                    component_var=Decimal(str(component_var_value)),
                    risk_contribution_pct=Decimal(str(risk_contribution))
                )
                
                component_vars.append(component_var)
                self.db.add(component_var)

            await self.db.commit()
            
            logger.info(f"Component VaR calculated for {len(component_vars)} positions")
            return component_vars

        except Exception as e:
            logger.error(f"Component VaR calculation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def calculate_correlation_matrix(
        self,
        symbols: List[str],
        lookback_days: int = 252,
        account_id: Optional[UUID] = None
    ) -> CorrelationMatrix:
        """
        Calculate correlation matrix with principal component analysis
        
        Args:
            symbols: List of symbols to analyze
            lookback_days: Historical data lookback period
            account_id: Optional account identifier
            
        Returns:
            CorrelationMatrix object
        """
        try:
            # Get historical price data
            price_data = await self._get_historical_prices(symbols, lookback_days)
            returns_data = self._calculate_returns(price_data)
            
            # Create returns matrix
            returns_matrix = np.array([returns_data[symbol] for symbol in symbols]).T
            
            # Calculate correlation matrix
            correlation_matrix = np.corrcoef(returns_matrix.T)
            
            # Principal component analysis
            eigenvalues, eigenvectors = eigh(correlation_matrix)
            eigenvalues = eigenvalues[::-1]  # Sort descending
            eigenvectors = eigenvectors[:, ::-1]
            
            # Calculate explained variance
            total_variance = np.sum(eigenvalues)
            explained_variance = eigenvalues / total_variance
            cumulative_variance = np.cumsum(explained_variance)
            
            # Find number of components for 95% variance
            components_95 = np.argmax(cumulative_variance >= 0.95) + 1
            
            # Create correlation matrix record
            corr_matrix = CorrelationMatrix(
                id=uuid4(),
                account_id=account_id,
                symbols=symbols,
                correlation_matrix=correlation_matrix.tolist(),
                eigenvalues=eigenvalues.tolist(),
                eigenvectors=eigenvectors.tolist(),
                explained_variance=explained_variance.tolist(),
                components_95_pct=components_95,
                lookback_days=lookback_days,
                calculation_timestamp=datetime.utcnow()
            )

            self.db.add(corr_matrix)
            await self.db.commit()
            await self.db.refresh(corr_matrix)

            # Cache correlation matrix
            cache_key = f"{'-'.join(sorted(symbols))}_{lookback_days}"
            self._correlation_cache[cache_key] = correlation_matrix
            self._cache_timestamp = datetime.utcnow()

            logger.info(f"Correlation matrix calculated for {len(symbols)} symbols")
            return corr_matrix

        except Exception as e:
            logger.error(f"Correlation matrix calculation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def run_stress_test(
        self,
        account_id: UUID,
        scenario_id: UUID,
        test_type: StressTestTypeEnum = StressTestTypeEnum.HYPOTHETICAL
    ) -> StressTest:
        """
        Run stress test using predefined scenario
        
        Args:
            account_id: Account identifier
            scenario_id: Risk scenario to apply
            test_type: Type of stress test
            
        Returns:
            StressTest object with results
        """
        try:
            # Get risk scenario
            scenario = await self.db.get(RiskScenario, scenario_id)
            if not scenario:
                raise ValueError("Risk scenario not found")

            # Get portfolio positions
            positions = await self._get_portfolio_positions(account_id)
            if not positions:
                raise ValueError("No positions found for stress test")

            # Calculate current portfolio value
            current_portfolio_value = sum(pos.market_value for pos in positions)

            # Apply stress scenario
            stressed_portfolio_value = Decimal('0')
            stress_results = []

            for position in positions:
                # Get shock for this symbol (default to 0 if not specified)
                shock = scenario.asset_shocks.get(position.symbol, 0.0)
                
                # Calculate stressed position value
                stressed_value = position.market_value * (Decimal('1') + Decimal(str(shock)))
                stressed_portfolio_value += stressed_value
                
                # Create stress test result
                result = StressTestResult(
                    id=uuid4(),
                    symbol=position.symbol,
                    current_value=position.market_value,
                    stressed_value=stressed_value,
                    shock_applied=Decimal(str(shock)),
                    pnl_impact=stressed_value - position.market_value
                )
                
                stress_results.append(result)

            # Calculate portfolio-level metrics
            total_pnl_impact = stressed_portfolio_value - current_portfolio_value
            pnl_impact_pct = (total_pnl_impact / current_portfolio_value) * 100 if current_portfolio_value > 0 else Decimal('0')

            # Create stress test record
            stress_test = StressTest(
                id=uuid4(),
                account_id=account_id,
                scenario_id=scenario_id,
                test_type=test_type,
                current_portfolio_value=current_portfolio_value,
                stressed_portfolio_value=stressed_portfolio_value,
                total_pnl_impact=total_pnl_impact,
                pnl_impact_pct=pnl_impact_pct,
                test_timestamp=datetime.utcnow(),
                results=stress_results
            )

            self.db.add(stress_test)
            for result in stress_results:
                result.stress_test_id = stress_test.id
                self.db.add(result)

            await self.db.commit()
            await self.db.refresh(stress_test)

            logger.info(f"Stress test completed: {scenario.name}, Impact: {total_pnl_impact:.2f}")
            return stress_test

        except Exception as e:
            logger.error(f"Stress test failed: {str(e)}")
            await self.db.rollback()
            raise

    async def calculate_portfolio_risk_metrics(
        self,
        account_id: UUID,
        horizon: RiskHorizonEnum = RiskHorizonEnum.ONE_DAY
    ) -> PortfolioRiskMetrics:
        """
        Calculate comprehensive portfolio risk metrics
        
        Args:
            account_id: Account identifier
            horizon: Risk measurement horizon
            
        Returns:
            PortfolioRiskMetrics object
        """
        try:
            # Get portfolio positions
            positions = await self._get_portfolio_positions(account_id)
            if not positions:
                raise ValueError("No positions found for risk metrics calculation")

            # Calculate basic portfolio metrics
            total_value = sum(pos.market_value for pos in positions)
            num_positions = len(positions)
            
            # Calculate concentration metrics
            position_weights = [float(pos.market_value / total_value) for pos in positions]
            max_position_weight = max(position_weights)
            
            # Herfindahl-Hirschman Index for concentration
            hhi = sum(w**2 for w in position_weights)
            
            # Calculate diversification metrics
            effective_positions = 1 / hhi if hhi > 0 else 0
            diversification_ratio = effective_positions / num_positions if num_positions > 0 else 0

            # Get historical data for volatility calculations
            lookback_days = 252 if horizon == RiskHorizonEnum.QUARTERLY else 30
            price_data = await self._get_historical_prices(
                [pos.symbol for pos in positions],
                lookback_days
            )
            
            returns_data = self._calculate_returns(price_data)
            portfolio_returns = await self._calculate_portfolio_returns(positions, returns_data)
            
            # Calculate volatility metrics
            portfolio_volatility = float(np.std(portfolio_returns) * np.sqrt(252))  # Annualized
            
            # Calculate tail risk metrics
            var_95 = float(np.percentile(portfolio_returns, 5))  # 95% VaR
            var_99 = float(np.percentile(portfolio_returns, 1))  # 99% VaR
            
            # Expected Shortfall (Conditional VaR)
            es_95 = float(np.mean([r for r in portfolio_returns if r <= var_95]))
            es_99 = float(np.mean([r for r in portfolio_returns if r <= var_99]))
            
            # Skewness and Kurtosis
            skewness = float(stats.skew(portfolio_returns))
            kurtosis = float(stats.kurtosis(portfolio_returns))
            
            # Maximum Drawdown calculation
            cumulative_returns = np.cumprod(1 + np.array(portfolio_returns))
            running_max = np.maximum.accumulate(cumulative_returns)
            drawdowns = (cumulative_returns - running_max) / running_max
            max_drawdown = float(np.min(drawdowns))

            # Create portfolio risk metrics record
            risk_metrics = PortfolioRiskMetrics(
                id=uuid4(),
                account_id=account_id,
                total_portfolio_value=total_value,
                num_positions=num_positions,
                max_position_weight=Decimal(str(max_position_weight)),
                concentration_hhi=Decimal(str(hhi)),
                effective_positions=Decimal(str(effective_positions)),
                diversification_ratio=Decimal(str(diversification_ratio)),
                portfolio_volatility=Decimal(str(portfolio_volatility)),
                var_95=Decimal(str(var_95)),
                var_99=Decimal(str(var_99)),
                expected_shortfall_95=Decimal(str(es_95)),
                expected_shortfall_99=Decimal(str(es_99)),
                max_drawdown=Decimal(str(max_drawdown)),
                skewness=Decimal(str(skewness)),
                kurtosis=Decimal(str(kurtosis)),
                horizon=horizon,
                calculation_timestamp=datetime.utcnow()
            )

            self.db.add(risk_metrics)
            await self.db.commit()
            await self.db.refresh(risk_metrics)

            logger.info(f"Portfolio risk metrics calculated: Vol={portfolio_volatility:.2%}, VaR95={var_95:.2%}")
            return risk_metrics

        except Exception as e:
            logger.error(f"Portfolio risk metrics calculation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def get_risk_dashboard(self, account_id: UUID) -> RiskDashboard:
        """
        Get comprehensive risk dashboard data
        
        Args:
            account_id: Account identifier
            
        Returns:
            RiskDashboard with all risk metrics
        """
        try:
            # Get latest VaR calculations
            var_query = select(VaRCalculation).where(
                VaRCalculation.account_id == account_id
            ).order_by(desc(VaRCalculation.calculation_timestamp)).limit(5)
            
            var_calculations = (await self.db.execute(var_query)).scalars().all()

            # Get latest portfolio risk metrics
            metrics_query = select(PortfolioRiskMetrics).where(
                PortfolioRiskMetrics.account_id == account_id
            ).order_by(desc(PortfolioRiskMetrics.calculation_timestamp)).limit(1)
            
            latest_metrics = (await self.db.execute(metrics_query)).scalar_one_or_none()

            # Get recent stress tests
            stress_query = select(StressTest).where(
                StressTest.account_id == account_id
            ).order_by(desc(StressTest.test_timestamp)).limit(5)
            
            stress_tests = (await self.db.execute(stress_query)).scalars().all()

            # Get correlation matrices
            corr_query = select(CorrelationMatrix).where(
                CorrelationMatrix.account_id == account_id
            ).order_by(desc(CorrelationMatrix.calculation_timestamp)).limit(3)
            
            correlation_matrices = (await self.db.execute(corr_query)).scalars().all()

            return RiskDashboard(
                var_calculations=var_calculations,
                portfolio_metrics=latest_metrics,
                stress_tests=stress_tests,
                correlation_matrices=correlation_matrices,
                last_updated=datetime.utcnow()
            )

        except Exception as e:
            logger.error(f"Risk dashboard generation failed: {str(e)}")
            raise

    # Private helper methods

    async def _get_portfolio_positions(
        self, 
        account_id: UUID, 
        symbols: Optional[List[str]] = None
    ) -> List[Position]:
        """Get portfolio positions for account"""
        query = select(Position).where(Position.account_id == account_id)
        
        if symbols:
            query = query.where(Position.symbol.in_(symbols))
            
        result = await self.db.execute(query)
        return result.scalars().all()

    async def _get_historical_prices(
        self, 
        symbols: List[str], 
        lookback_days: int
    ) -> Dict[str, List[float]]:
        """Get historical price data for symbols"""
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=lookback_days)
        
        price_data = {}
        
        for symbol in symbols:
            # Get OHLCV data
            query = select(OHLCVData).where(
                and_(
                    OHLCVData.symbol == symbol,
                    OHLCVData.timestamp >= start_date,
                    OHLCVData.timestamp <= end_date
                )
            ).order_by(OHLCVData.timestamp)
            
            result = await self.db.execute(query)
            ohlcv_data = result.scalars().all()
            
            if ohlcv_data:
                price_data[symbol] = [float(data.close) for data in ohlcv_data]
            else:
                # Fallback to tick data if OHLCV not available
                tick_query = select(TickData).where(
                    and_(
                        TickData.symbol == symbol,
                        TickData.timestamp >= start_date,
                        TickData.timestamp <= end_date
                    )
                ).order_by(TickData.timestamp)
                
                tick_result = await self.db.execute(tick_query)
                tick_data = tick_result.scalars().all()
                
                if tick_data:
                    # Sample daily closes from tick data
                    daily_prices = []
                    current_date = None
                    
                    for tick in tick_data:
                        tick_date = tick.timestamp.date()
                        if current_date != tick_date:
                            if current_date is not None:
                                daily_prices.append(float(tick.bid))
                            current_date = tick_date
                    
                    price_data[symbol] = daily_prices
                else:
                    logger.warning(f"No price data found for symbol: {symbol}")
                    price_data[symbol] = []
        
        return price_data

    def _calculate_returns(self, price_data: Dict[str, List[float]]) -> Dict[str, List[float]]:
        """Calculate returns from price data"""
        returns_data = {}
        
        for symbol, prices in price_data.items():
            if len(prices) > 1:
                returns = []
                for i in range(1, len(prices)):
                    if prices[i-1] != 0:
                        ret = (prices[i] - prices[i-1]) / prices[i-1]
                        returns.append(ret)
                    else:
                        returns.append(0.0)
                returns_data[symbol] = returns
            else:
                returns_data[symbol] = []
        
        return returns_data

    async def _calculate_portfolio_returns(
        self, 
        positions: List[Position], 
        returns_data: Dict[str, List[float]]
    ) -> List[float]:
        """Calculate portfolio returns from position weights and asset returns"""
        # Calculate position weights
        total_value = sum(pos.market_value for pos in positions)
        weights = {pos.symbol: float(pos.market_value / total_value) for pos in positions}
        
        # Find minimum length of returns data
        min_length = min(len(returns_data.get(pos.symbol, [])) for pos in positions)
        if min_length == 0:
            return []
        
        # Calculate portfolio returns
        portfolio_returns = []
        for i in range(min_length):
            portfolio_return = sum(
                weights.get(pos.symbol, 0) * returns_data.get(pos.symbol, [0] * (i+1))[i]
                for pos in positions
            )
            portfolio_returns.append(portfolio_return)
        
        return portfolio_returns

    def _calculate_historical_var(
        self, 
        returns: List[float], 
        confidence_level: float, 
        horizon_days: int
    ) -> float:
        """Calculate Historical VaR"""
        if not returns:
            return 0.0
        
        # Scale returns for horizon
        scaled_returns = [r * np.sqrt(horizon_days) for r in returns]
        
        # Calculate percentile
        percentile = (1 - confidence_level) * 100
        var_value = np.percentile(scaled_returns, percentile)
        
        return abs(var_value)

    def _calculate_expected_shortfall(
        self, 
        returns: List[float], 
        confidence_level: float, 
        horizon_days: int
    ) -> float:
        """Calculate Expected Shortfall (Conditional VaR)"""
        if not returns:
            return 0.0
        
        # Scale returns for horizon
        scaled_returns = [r * np.sqrt(horizon_days) for r in returns]
        
        # Calculate VaR threshold
        percentile = (1 - confidence_level) * 100
        var_threshold = np.percentile(scaled_returns, percentile)
        
        # Calculate expected shortfall
        tail_losses = [r for r in scaled_returns if r <= var_threshold]
        if tail_losses:
            es_value = np.mean(tail_losses)
            return abs(es_value)
        
        return abs(var_threshold)

    async def _calculate_monte_carlo_var(
        self,
        positions: List[Position],
        returns_data: Dict[str, List[float]],
        confidence_level: float,
        horizon_days: int,
        num_simulations: int = 10000
    ) -> Tuple[float, float]:
        """Calculate Monte Carlo VaR and Expected Shortfall"""
        # Create returns matrix
        symbols = [pos.symbol for pos in positions]
        returns_matrix = np.array([returns_data.get(symbol, []) for symbol in symbols])
        
        if returns_matrix.size == 0:
            return 0.0, 0.0
        
        # Calculate mean and covariance
        mean_returns = np.mean(returns_matrix, axis=1)
        cov_matrix = np.cov(returns_matrix)
        
        # Portfolio weights
        total_value = sum(pos.market_value for pos in positions)
        weights = np.array([float(pos.market_value / total_value) for pos in positions])
        
        # Monte Carlo simulation
        simulated_returns = []
        for _ in range(num_simulations):
            # Generate random returns
            random_returns = np.random.multivariate_normal(mean_returns, cov_matrix)
            
            # Calculate portfolio return
            portfolio_return = np.dot(weights, random_returns) * np.sqrt(horizon_days)
            simulated_returns.append(portfolio_return)
        
        # Calculate VaR and ES
        percentile = (1 - confidence_level) * 100
        var_value = abs(np.percentile(simulated_returns, percentile))
        
        # Expected Shortfall
        var_threshold = np.percentile(simulated_returns, percentile)
        tail_losses = [r for r in simulated_returns if r <= var_threshold]
        es_value = abs(np.mean(tail_losses)) if tail_losses else var_value
        
        return var_value, es_value

    def _calculate_parametric_var(
        self, 
        returns: List[float], 
        confidence_level: float, 
        horizon_days: int
    ) -> float:
        """Calculate Parametric VaR assuming normal distribution"""
        if not returns:
            return 0.0
        
        # Calculate mean and standard deviation
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        
        # Z-score for confidence level
        z_score = stats.norm.ppf(1 - confidence_level)
        
        # Parametric VaR
        var_value = abs((mean_return + z_score * std_return) * np.sqrt(horizon_days))
        
        return var_value

    def _calculate_parametric_es(
        self, 
        returns: List[float], 
        confidence_level: float, 
        horizon_days: int
    ) -> float:
        """Calculate Parametric Expected Shortfall"""
        if not returns:
            return 0.0
        
        # Calculate mean and standard deviation
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        
        # Z-score for confidence level
        z_score = stats.norm.ppf(1 - confidence_level)
        
        # Expected Shortfall for normal distribution
        es_value = abs((mean_return - std_return * stats.norm.pdf(z_score) / (1 - confidence_level)) * np.sqrt(horizon_days))
        
        return es_value

    def _calculate_cornish_fisher_var(
        self, 
        returns: List[float], 
        confidence_level: float, 
        horizon_days: int
    ) -> float:
        """Calculate Cornish-Fisher VaR with skewness and kurtosis adjustment"""
        if not returns:
            return 0.0
        
        # Calculate moments
        mean_return = np.mean(returns)
        std_return = np.std(returns)
        skewness = stats.skew(returns)
        kurtosis = stats.kurtosis(returns)
        
        # Z-score for confidence level
        z = stats.norm.ppf(1 - confidence_level)
        
        # Cornish-Fisher expansion
        cf_adjustment = (
            z + (z**2 - 1) * skewness / 6 +
            (z**3 - 3*z) * kurtosis / 24 -
            (2*z**3 - 5*z) * (skewness**2) / 36
        )
        
        # Cornish-Fisher VaR
        var_value = abs((mean_return + cf_adjustment * std_return) * np.sqrt(horizon_days))
        
        return var_value

    def _calculate_validation_metrics(
        self, 
        returns: List[float], 
        var_value: float, 
        confidence_level: float
    ) -> Dict[str, Any]:
        """Calculate VaR validation metrics"""
        if not returns:
            return {}
        
        # Backtesting - count violations
        violations = sum(1 for r in returns if abs(r) > var_value)
        total_observations = len(returns)
        violation_rate = violations / total_observations if total_observations > 0 else 0
        expected_violations = 1 - confidence_level
        
        # Kupiec test statistic
        if violations > 0 and total_observations > 0:
            likelihood_ratio = -2 * np.log(
                ((1 - expected_violations)**(total_observations - violations)) *
                (expected_violations**violations) /
                ((1 - violation_rate)**(total_observations - violations)) *
                (violation_rate**violations)
            )
        else:
            likelihood_ratio = 0.0
        
        return {
            "violations": violations,
            "total_observations": total_observations,
            "violation_rate": violation_rate,
            "expected_violation_rate": expected_violations,
            "kupiec_lr_statistic": likelihood_ratio,
            "kupiec_p_value": 1 - stats.chi2.cdf(likelihood_ratio, 1) if likelihood_ratio > 0 else 1.0
        }

    async def create_risk_scenario(
        self,
        scenario_data: RiskScenarioCreate
    ) -> RiskScenario:
        """Create a new risk scenario for stress testing"""
        try:
            scenario = RiskScenario(
                id=uuid4(),
                name=scenario_data.name,
                description=scenario_data.description,
                scenario_type=scenario_data.scenario_type,
                asset_shocks=scenario_data.asset_shocks,
                created_timestamp=datetime.utcnow()
            )
            
            self.db.add(scenario)
            await self.db.commit()
            await self.db.refresh(scenario)
            
            logger.info(f"Risk scenario created: {scenario.name}")
            return scenario
            
        except Exception as e:
            logger.error(f"Risk scenario creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def batch_calculate_var(
        self,
        request: BatchVaRRequest
    ) -> BatchProcessingStatus:
        """Process batch VaR calculations for multiple accounts/methods"""
        try:
            batch_id = uuid4()
            total_calculations = len(request.account_ids) * len(request.methods)
            completed = 0
            failed = 0
            results = []
            
            for account_id in request.account_ids:
                for method in request.methods:
                    try:
                        var_calc = await self.calculate_var(
                            account_id=account_id,
                            method=method,
                            confidence_level=request.confidence_level,
                            horizon_days=request.horizon_days,
                            lookback_days=request.lookback_days
                        )
                        results.append(var_calc.id)
                        completed += 1
                        
                    except Exception as e:
                        logger.error(f"Batch VaR calculation failed for {account_id}, {method}: {str(e)}")
                        failed += 1
            
            return BatchProcessingStatus(
                batch_id=batch_id,
                total_items=total_calculations,
                completed_items=completed,
                failed_items=failed,
                success_rate=(completed / total_calculations) * 100 if total_calculations > 0 else 0,
                results=results,
                processing_time_seconds=(datetime.utcnow() - datetime.utcnow()).total_seconds(),
                status="completed"
            )
            
        except Exception as e:
            logger.error(f"Batch VaR processing failed: {str(e)}")
            raise

    async def detect_correlation_changes(
        self,
        symbols: List[str],
        lookback_days: int = 252,
        threshold: float = 0.3
    ) -> List[CorrelationChange]:
        """Detect significant changes in correlation structure"""
        try:
            # Calculate current correlation matrix
            current_corr = await self.calculate_correlation_matrix(symbols, lookback_days)
            
            # Get historical correlation matrix (previous period)
            historical_end = datetime.utcnow() - timedelta(days=lookback_days)
            historical_start = historical_end - timedelta(days=lookback_days)
            
            historical_price_data = {}
            for symbol in symbols:
                query = select(OHLCVData).where(
                    and_(
                        OHLCVData.symbol == symbol,
                        OHLCVData.timestamp >= historical_start,
                        OHLCVData.timestamp <= historical_end
                    )
                ).order_by(OHLCVData.timestamp)
                
                result = await self.db.execute(query)
                ohlcv_data = result.scalars().all()
                historical_price_data[symbol] = [float(data.close) for data in ohlcv_data]
            
            historical_returns = self._calculate_returns(historical_price_data)
            historical_matrix = np.array([historical_returns[symbol] for symbol in symbols]).T
            historical_corr_matrix = np.corrcoef(historical_matrix.T)
            
            # Detect significant changes
            changes = []
            current_matrix = np.array(current_corr.correlation_matrix)
            
            for i in range(len(symbols)):
                for j in range(i+1, len(symbols)):
                    current_corr_val = current_matrix[i][j]
                    historical_corr_val = historical_corr_matrix[i][j]
                    change = abs(current_corr_val - historical_corr_val)
                    
                    if change > threshold:
                        correlation_change = CorrelationChange(
                            id=uuid4(),
                            correlation_matrix_id=current_corr.id,
                            symbol_pair=f"{symbols[i]}-{symbols[j]}",
                            previous_correlation=Decimal(str(historical_corr_val)),
                            current_correlation=Decimal(str(current_corr_val)),
                            change_magnitude=Decimal(str(change)),
                            change_direction="increase" if current_corr_val > historical_corr_val else "decrease",
                            detection_timestamp=datetime.utcnow()
                        )
                        
                        changes.append(correlation_change)
                        self.db.add(correlation_change)
            
            if changes:
                await self.db.commit()
                logger.info(f"Detected {len(changes)} significant correlation changes")
            
            return changes
            
        except Exception as e:
            logger.error(f"Correlation change detection failed: {str(e)}")
            await self.db.rollback()
            raise
