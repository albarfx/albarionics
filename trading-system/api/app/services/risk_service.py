"""
Risk Management Service
Core business logic for risk management, position sizing, and risk validation
"""
import logging
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, func
import math
import statistics

from app.models.risk import (
    RiskLimits, AccountMetrics, DrawdownHistory, RiskEvent, 
    DailyRiskSummary, PositionRisk, RiskLimitType, RiskStatus, 
    PositionSizingMethod
)
from app.models.trading import Account, Trade, Position
from app.schemas.risk import (
    RiskLimitsCreate, RiskLimitsUpdate, PositionSizeRequest, 
    PositionSizeResponse, TradeRiskValidationRequest, RiskValidationResult,
    EmergencyStopRequest, EmergencyStopResponse
)
from app.services.base_service import BaseService
from app.core.exceptions import ValidationException, TradingSystemException

logger = logging.getLogger(__name__)


class RiskManagementService(BaseService):
    """Risk management service for trading operations"""

    def __init__(self, db: Session):
        super().__init__(db)
        self.logger = logger

    # Risk Limits Management
    async def create_risk_limits(self, risk_limits_data: RiskLimitsCreate) -> RiskLimits:
        """Create new risk limits for an account"""
        try:
            # Validate account exists
            account = self.db.query(Account).filter(
                Account.account_id == risk_limits_data.account_id
            ).first()
            if not account:
                raise ValidationException(f"Account {risk_limits_data.account_id} not found")

            # Check for existing limits of same type
            existing = self.db.query(RiskLimits).filter(
                and_(
                    RiskLimits.account_id == risk_limits_data.account_id,
                    RiskLimits.limit_type == risk_limits_data.limit_type,
                    RiskLimits.symbol == risk_limits_data.symbol,
                    RiskLimits.is_active == True
                )
            ).first()

            if existing:
                raise ValidationException(
                    f"Active risk limit of type {risk_limits_data.limit_type} already exists"
                )

            # Create risk limits
            risk_limits = RiskLimits(**risk_limits_data.dict())
            self.db.add(risk_limits)
            self.db.commit()
            self.db.refresh(risk_limits)

            self.logger.info(f"Created risk limits for account {risk_limits_data.account_id}")
            return risk_limits

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating risk limits: {str(e)}")
            raise

    async def update_risk_limits(self, limits_id: int, update_data: RiskLimitsUpdate) -> RiskLimits:
        """Update existing risk limits"""
        try:
            risk_limits = self.db.query(RiskLimits).filter(RiskLimits.id == limits_id).first()
            if not risk_limits:
                raise ValidationException(f"Risk limits {limits_id} not found")

            # Update fields
            for field, value in update_data.dict(exclude_unset=True).items():
                setattr(risk_limits, field, value)

            self.db.commit()
            self.db.refresh(risk_limits)

            self.logger.info(f"Updated risk limits {limits_id}")
            return risk_limits

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating risk limits: {str(e)}")
            raise

    async def get_risk_limits(self, account_id: str, symbol: Optional[str] = None) -> List[RiskLimits]:
        """Get risk limits for an account"""
        query = self.db.query(RiskLimits).filter(
            and_(
                RiskLimits.account_id == account_id,
                RiskLimits.is_active == True
            )
        )

        if symbol:
            query = query.filter(
                or_(RiskLimits.symbol == symbol, RiskLimits.symbol.is_(None))
            )

        return query.all()

    # Position Sizing Algorithms
    async def calculate_position_size(self, request: PositionSizeRequest) -> PositionSizeResponse:
        """Calculate optimal position size based on risk parameters"""
        try:
            # Get account information
            account = await self._get_account_with_metrics(request.account_id)
            if not account:
                raise ValidationException(f"Account {request.account_id} not found")

            # Get risk limits
            risk_limits = await self.get_risk_limits(request.account_id, request.symbol)
            account_limits = self._get_account_risk_limits(risk_limits)

            # Determine account equity
            account_equity = request.account_equity or account.equity
            if account_equity <= 0:
                raise ValidationException("Account equity must be positive")

            # Determine risk percentage
            risk_percent = request.risk_percent or account_limits.get('risk_percent_per_trade', Decimal('2.0'))

            # Determine sizing method
            sizing_method = request.sizing_method or account_limits.get('position_sizing_method', PositionSizingMethod.FIXED_PERCENT)

            # Calculate position size based on method
            if sizing_method == PositionSizingMethod.FIXED_PERCENT:
                result = await self._calculate_fixed_percent_size(
                    request, account_equity, risk_percent, account_limits
                )
            elif sizing_method == PositionSizingMethod.VOLATILITY_BASED:
                result = await self._calculate_volatility_based_size(
                    request, account_equity, risk_percent, account_limits
                )
            elif sizing_method == PositionSizingMethod.ATR_BASED:
                result = await self._calculate_atr_based_size(
                    request, account_equity, risk_percent, account_limits
                )
            elif sizing_method == PositionSizingMethod.KELLY_CRITERION:
                result = await self._calculate_kelly_criterion_size(
                    request, account_equity, risk_percent, account_limits
                )
            else:
                result = await self._calculate_fixed_fractional_size(
                    request, account_equity, risk_percent, account_limits
                )

            # Apply maximum position size limits
            max_position_size = account_limits.get('max_position_size')
            if max_position_size and result.recommended_size > max_position_size:
                result.warnings.append(f"Position size limited by maximum limit: {max_position_size}")
                result.recommended_size = max_position_size

            # Validate against account limits
            await self._validate_position_size_limits(result, account_limits, account_equity)

            self.logger.info(f"Calculated position size for {request.symbol}: {result.recommended_size}")
            return result

        except Exception as e:
            self.logger.error(f"Error calculating position size: {str(e)}")
            raise

    async def _calculate_fixed_percent_size(
        self, 
        request: PositionSizeRequest, 
        account_equity: Decimal, 
        risk_percent: Decimal,
        account_limits: Dict
    ) -> PositionSizeResponse:
        """Calculate position size using fixed percentage method"""
        
        # Calculate risk amount
        risk_amount = account_equity * (risk_percent / Decimal('100'))
        
        # Calculate stop loss distance
        stop_loss_distance = await self._calculate_stop_loss_distance(request)
        if stop_loss_distance <= 0:
            raise ValidationException("Stop loss distance must be positive")

        # Calculate position size
        # Position Size = Risk Amount / Stop Loss Distance
        recommended_size = risk_amount / stop_loss_distance
        recommended_size = recommended_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        # Calculate maximum size (account equity / current price)
        current_price = request.entry_price or await self._get_current_price(request.symbol)
        max_size = account_equity / current_price if current_price > 0 else recommended_size

        return PositionSizeResponse(
            recommended_size=recommended_size,
            max_size=max_size,
            risk_amount=risk_amount,
            risk_percent=risk_percent,
            sizing_method=PositionSizingMethod.FIXED_PERCENT,
            account_equity=account_equity,
            stop_loss_distance=stop_loss_distance,
            stop_loss_pips=request.stop_loss_pips,
            warnings=[]
        )

    async def _calculate_volatility_based_size(
        self, 
        request: PositionSizeRequest, 
        account_equity: Decimal, 
        risk_percent: Decimal,
        account_limits: Dict
    ) -> PositionSizeResponse:
        """Calculate position size based on volatility (ATR)"""
        
        # Get historical volatility (simplified - would use actual ATR calculation)
        volatility = await self._get_symbol_volatility(request.symbol)
        if volatility <= 0:
            # Fallback to fixed percent if volatility unavailable
            return await self._calculate_fixed_percent_size(request, account_equity, risk_percent, account_limits)

        # Adjust risk based on volatility
        # Higher volatility = smaller position size
        volatility_adjustment = Decimal('1.0') / (Decimal('1.0') + volatility)
        adjusted_risk_percent = risk_percent * volatility_adjustment

        # Calculate using adjusted risk
        risk_amount = account_equity * (adjusted_risk_percent / Decimal('100'))
        stop_loss_distance = await self._calculate_stop_loss_distance(request)
        
        recommended_size = risk_amount / stop_loss_distance
        recommended_size = recommended_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        current_price = request.entry_price or await self._get_current_price(request.symbol)
        max_size = account_equity / current_price if current_price > 0 else recommended_size

        warnings = [f"Position size adjusted for volatility: {volatility:.4f}"]

        return PositionSizeResponse(
            recommended_size=recommended_size,
            max_size=max_size,
            risk_amount=risk_amount,
            risk_percent=adjusted_risk_percent,
            sizing_method=PositionSizingMethod.VOLATILITY_BASED,
            account_equity=account_equity,
            stop_loss_distance=stop_loss_distance,
            stop_loss_pips=request.stop_loss_pips,
            warnings=warnings
        )

    async def _calculate_atr_based_size(
        self, 
        request: PositionSizeRequest, 
        account_equity: Decimal, 
        risk_percent: Decimal,
        account_limits: Dict
    ) -> PositionSizeResponse:
        """Calculate position size based on Average True Range (ATR)"""
        
        # Get ATR value (simplified - would calculate actual ATR)
        atr = await self._get_symbol_atr(request.symbol)
        if atr <= 0:
            return await self._calculate_fixed_percent_size(request, account_equity, risk_percent, account_limits)

        # Use ATR as stop loss distance if not provided
        if not request.stop_loss_pips and not request.stop_loss_price:
            # Use 2x ATR as default stop loss
            stop_loss_distance = atr * Decimal('2.0')
        else:
            stop_loss_distance = await self._calculate_stop_loss_distance(request)

        risk_amount = account_equity * (risk_percent / Decimal('100'))
        recommended_size = risk_amount / stop_loss_distance
        recommended_size = recommended_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        current_price = request.entry_price or await self._get_current_price(request.symbol)
        max_size = account_equity / current_price if current_price > 0 else recommended_size

        warnings = [f"Position size based on ATR: {atr:.5f}"]

        return PositionSizeResponse(
            recommended_size=recommended_size,
            max_size=max_size,
            risk_amount=risk_amount,
            risk_percent=risk_percent,
            sizing_method=PositionSizingMethod.ATR_BASED,
            account_equity=account_equity,
            stop_loss_distance=stop_loss_distance,
            warnings=warnings
        )

    async def _calculate_kelly_criterion_size(
        self, 
        request: PositionSizeRequest, 
        account_equity: Decimal, 
        risk_percent: Decimal,
        account_limits: Dict
    ) -> PositionSizeResponse:
        """Calculate position size using Kelly Criterion"""
        
        # Get historical win rate and average win/loss
        win_rate, avg_win, avg_loss = await self._get_trading_statistics(request.account_id, request.symbol)
        
        if win_rate <= 0 or avg_win <= 0 or avg_loss <= 0:
            # Fallback to fixed percent if insufficient data
            return await self._calculate_fixed_percent_size(request, account_equity, risk_percent, account_limits)

        # Kelly Criterion: f = (bp - q) / b
        # where: f = fraction of capital to wager
        #        b = odds received on the wager (avg_win / avg_loss)
        #        p = probability of winning (win_rate)
        #        q = probability of losing (1 - win_rate)
        
        b = avg_win / avg_loss
        p = win_rate
        q = Decimal('1.0') - win_rate
        
        kelly_fraction = (b * p - q) / b
        
        # Cap Kelly fraction at risk_percent for safety
        max_kelly = risk_percent / Decimal('100')
        kelly_fraction = min(kelly_fraction, max_kelly)
        
        if kelly_fraction <= 0:
            kelly_fraction = risk_percent / Decimal('100')

        # Calculate position size
        risk_amount = account_equity * kelly_fraction
        stop_loss_distance = await self._calculate_stop_loss_distance(request)
        
        recommended_size = risk_amount / stop_loss_distance
        recommended_size = recommended_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        current_price = request.entry_price or await self._get_current_price(request.symbol)
        max_size = account_equity / current_price if current_price > 0 else recommended_size

        warnings = [
            f"Kelly Criterion applied: {kelly_fraction:.4f}",
            f"Based on win rate: {win_rate:.2%}, avg win/loss: {b:.2f}"
        ]

        return PositionSizeResponse(
            recommended_size=recommended_size,
            max_size=max_size,
            risk_amount=risk_amount,
            risk_percent=kelly_fraction * Decimal('100'),
            sizing_method=PositionSizingMethod.KELLY_CRITERION,
            account_equity=account_equity,
            stop_loss_distance=stop_loss_distance,
            warnings=warnings
        )

    async def _calculate_fixed_fractional_size(
        self, 
        request: PositionSizeRequest, 
        account_equity: Decimal, 
        risk_percent: Decimal,
        account_limits: Dict
    ) -> PositionSizeResponse:
        """Calculate position size using fixed fractional method"""
        
        # Fixed fractional: always risk the same percentage of current equity
        risk_amount = account_equity * (risk_percent / Decimal('100'))
        stop_loss_distance = await self._calculate_stop_loss_distance(request)
        
        recommended_size = risk_amount / stop_loss_distance
        recommended_size = recommended_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        current_price = request.entry_price or await self._get_current_price(request.symbol)
        max_size = account_equity / current_price if current_price > 0 else recommended_size

        return PositionSizeResponse(
            recommended_size=recommended_size,
            max_size=max_size,
            risk_amount=risk_amount,
            risk_percent=risk_percent,
            sizing_method=PositionSizingMethod.FIXED_FRACTIONAL,
            account_equity=account_equity,
            stop_loss_distance=stop_loss_distance,
            stop_loss_pips=request.stop_loss_pips,
            warnings=[]
        )

    # Risk Validation
    async def validate_trade_risk(self, request: TradeRiskValidationRequest) -> RiskValidationResult:
        """Validate trade against all risk limits"""
        try:
            # Get account and risk limits
            account = await self._get_account_with_metrics(request.account_id)
            if not account:
                raise ValidationException(f"Account {request.account_id} not found")

            risk_limits = await self.get_risk_limits(request.account_id, request.symbol)
            account_limits = self._get_account_risk_limits(risk_limits)

            # Initialize validation result
            result = RiskValidationResult(
                is_valid=True,
                risk_score=Decimal('0'),
                risk_status=RiskStatus.SAFE,
                position_size_valid=True,
                daily_loss_valid=True,
                drawdown_valid=True,
                exposure_valid=True,
                leverage_valid=True,
                errors=[],
                warnings=[],
                recommendations=[]
            )

            # Validate position size
            await self._validate_position_size(request, account, account_limits, result)

            # Validate daily loss limits
            await self._validate_daily_loss_limits(request, account, account_limits, result)

            # Validate drawdown limits
            await self._validate_drawdown_limits(request, account, account_limits, result)

            # Validate exposure limits
            await self._validate_exposure_limits(request, account, account_limits, result)

            # Validate leverage limits
            await self._validate_leverage_limits(request, account, account_limits, result)

            # Calculate overall risk score
            result.risk_score = await self._calculate_risk_score(request, account, result)

            # Determine risk status
            result.risk_status = self._determine_risk_status(result.risk_score, len(result.errors))

            # Set overall validity
            result.is_valid = len(result.errors) == 0

            self.logger.info(f"Risk validation completed for {request.symbol}: {result.is_valid}")
            return result

        except Exception as e:
            self.logger.error(f"Error validating trade risk: {str(e)}")
            raise

    # Account Metrics and Monitoring
    async def update_account_metrics(self, account_id: str) -> AccountMetrics:
        """Update real-time account metrics"""
        try:
            # Get account information
            account = self.db.query(Account).filter(Account.account_id == account_id).first()
            if not account:
                raise ValidationException(f"Account {account_id} not found")

            # Calculate current metrics
            metrics_data = await self._calculate_account_metrics(account)

            # Update or create metrics record
            existing_metrics = self.db.query(AccountMetrics).filter(
                AccountMetrics.account_id == account_id
            ).order_by(desc(AccountMetrics.calculation_time)).first()

            if existing_metrics and (datetime.utcnow() - existing_metrics.calculation_time).seconds < 60:
                # Update existing record if less than 1 minute old
                for key, value in metrics_data.items():
                    setattr(existing_metrics, key, value)
                existing_metrics.calculation_time = datetime.utcnow()
                metrics = existing_metrics
            else:
                # Create new metrics record
                metrics = AccountMetrics(
                    account_id=account_id,
                    calculation_time=datetime.utcnow(),
                    **metrics_data
                )
                self.db.add(metrics)

            self.db.commit()
            self.db.refresh(metrics)

            # Check for risk events
            await self._check_risk_events(account_id, metrics)

            return metrics

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating account metrics: {str(e)}")
            raise

    # Emergency Actions
    async def emergency_stop(self, request: EmergencyStopRequest) -> EmergencyStopResponse:
        """Execute emergency stop procedures"""
        try:
            self.logger.warning(f"Emergency stop initiated for account {request.account_id}: {request.reason}")

            positions_closed = 0
            orders_cancelled = 0

            # Create emergency risk event
            risk_event = RiskEvent(
                account_id=request.account_id,
                event_type=RiskLimitType.DAILY_LOSS,  # Generic emergency type
                risk_status=RiskStatus.BREACH,
                current_value=Decimal('0'),
                limit_value=Decimal('0'),
                message=f"Emergency stop: {request.reason}",
                severity=4,  # Critical
                action_taken="Emergency stop executed"
            )
            self.db.add(risk_event)

            # Close positions if requested
            if request.close_positions:
                positions = self.db.query(Position).filter(
                    and_(
                        Position.account_id == request.account_id,
                        Position.status == "open"
                    )
                ).all()

                for position in positions:
                    # Mark position for closure (actual closure would be handled by MT5)
                    position.status = "closing"
                    positions_closed += 1

            # Cancel orders if requested
            if request.cancel_orders:
                # This would typically interface with MT5 to cancel pending orders
                orders_cancelled = await self._cancel_pending_orders(request.account_id)

            # Disable trading if requested
            if request.disable_trading:
                account = self.db.query(Account).filter(Account.account_id == request.account_id).first()
                if account:
                    account.is_active = False

            self.db.commit()

            response = EmergencyStopResponse(
                success=True,
                positions_closed=positions_closed,
                orders_cancelled=orders_cancelled,
                trading_disabled=request.disable_trading,
                message=f"Emergency stop completed: {positions_closed} positions closed, {orders_cancelled} orders cancelled"
            )

            self.logger.warning(f"Emergency stop completed for account {request.account_id}")
            return response

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error executing emergency stop: {str(e)}")
            raise

    # Helper Methods
    async def _get_account_with_metrics(self, account_id: str) -> Optional[Account]:
        """Get account with latest metrics"""
        return self.db.query(Account).filter(Account.account_id == account_id).first()

    def _get_account_risk_limits(self, risk_limits: List[RiskLimits]) -> Dict:
        """Extract risk limits into a dictionary for easy access"""
        limits = {}
        for limit in risk_limits:
            if limit.limit_type == RiskLimitType.POSITION_SIZE:
                limits['max_position_size'] = limit.max_position_size
            elif limit.limit_type == RiskLimitType.DAILY_LOSS:
                limits['max_daily_loss'] = limit.max_daily_loss
            elif limit.limit_type == RiskLimitType.DRAWDOWN:
                limits['max_drawdown_percent'] = limit.max_drawdown_percent
            elif limit.limit_type == RiskLimitType.EXPOSURE:
                limits['max_exposure_percent'] = limit.max_exposure_percent
            elif limit.limit_type == RiskLimitType.LEVERAGE:
                limits['max_leverage'] = limit.max_leverage
            
            # Common settings
            limits['risk_percent_per_trade'] = limit.risk_percent_per_trade
            limits['position_sizing_method'] = limit.position_sizing_method

        return limits

    async def _calculate_stop_loss_distance(self, request: PositionSizeRequest) -> Decimal:
        """Calculate stop loss distance in price units"""
        if request.stop_loss_price and request.entry_price:
            return abs(request.entry_price - request.stop_loss_price)
        elif request.stop_loss_pips:
            # Convert pips to price distance (simplified - would need symbol specifications)
            pip_value = await self._get_pip_value(request.symbol)
            return Decimal(str(request.stop_loss_pips)) * pip_value
        else:
            raise ValidationException("Either stop_loss_price or stop_loss_pips must be provided")

    async def _get_current_price(self, symbol: str) -> Decimal:
        """Get current market price for symbol (simplified)"""
        # This would interface with market data service
        return Decimal('1.0')  # Placeholder

    async def _get_pip_value(self, symbol: str) -> Decimal:
        """Get pip value for symbol (simplified)"""
        # This would get actual pip value from symbol specifications
        return Decimal('0.0001')  # Placeholder for most forex pairs

    async def _get_symbol_volatility(self, symbol: str) -> Decimal:
        """Get symbol volatility (simplified)"""
        # This would calculate actual volatility from historical data
        return Decimal('0.02')  # Placeholder

    async def _get_symbol_atr(self, symbol: str) -> Decimal:
        """Get Average True Range for symbol (simplified)"""
        # This would calculate actual ATR from historical data
        return Decimal('0.001')  # Placeholder

    async def _get_trading_statistics(self, account_id: str, symbol: str) -> Tuple[Decimal, Decimal, Decimal]:
        """Get trading statistics for Kelly Criterion (simplified)"""
        # This would analyze historical trades
        return Decimal('0.6'), Decimal('100'), Decimal('50')  # win_rate, avg_win, avg_loss

    async def _validate_position_size_limits(self, result: PositionSizeResponse, account_limits: Dict, account_equity: Decimal):
        """Validate position size against limits"""
        max_position_size = account_limits.get('max_position_size')
        if max_position_size and result.recommended_size > max_position_size:
            result.warnings.append(f"Position size exceeds maximum limit: {max_position_size}")

    async def _validate_position_size(self, request: TradeRiskValidationRequest, account: Account, limits: Dict, result: RiskValidationResult):
        """Validate position size"""
        max_position_size = limits.get('max_position_size')
        if max_position_size and request.volume > max_position_size:
            result.position_size_valid = False
            result.errors.append(f"Position size {request.volume} exceeds maximum limit {max_position_size}")

    async def _validate_daily_loss_limits(self, request: TradeRiskValidationRequest, account: Account, limits: Dict, result: RiskValidationResult):
        """Validate daily loss limits"""
        max_daily_loss = limits.get('max_daily_loss')
        if max_daily_loss:
            # Get current daily P&L (simplified)
            current_daily_pnl = Decimal('0')  # Would calculate actual daily P&L
            if current_daily_pnl < -max_daily_loss:
                result.daily_loss_valid = False
                result.errors.append(f"Daily loss limit exceeded: {current_daily_pnl}")

    async def _validate_drawdown_limits(self, request: TradeRiskValidationRequest, account: Account, limits: Dict, result: RiskValidationResult):
        """Validate drawdown limits"""
        max_drawdown_percent = limits.get('max_drawdown_percent')
        if max_drawdown_percent:
            # Calculate current drawdown (simplified)
            current_drawdown = Decimal('0')  # Would calculate actual drawdown
            if current_drawdown > max_drawdown_percent:
                result.drawdown_valid = False
                result.errors.append(f"Drawdown limit exceeded: {current_drawdown}%")

    async def _validate_exposure_limits(self, request: TradeRiskValidationRequest, account: Account, limits: Dict, result: RiskValidationResult):
        """Validate exposure limits"""
        max_exposure_percent = limits.get('max_exposure_percent')
        if max_exposure_percent:
            # Calculate current exposure (simplified)
            current_exposure = Decimal('0')  # Would calculate actual exposure
            if current_exposure > max_exposure_percent:
                result.exposure_valid = False
                result.errors.append(f"Exposure limit exceeded: {current_exposure}%")

    async def _validate_leverage_limits(self, request: TradeRiskValidationRequest, account: Account, limits: Dict, result: RiskValidationResult):
        """Validate leverage limits"""
        max_leverage = limits.get('max_leverage')
        if max_leverage:
            # Calculate current leverage (simplified)
            current_leverage = Decimal('1')  # Would calculate actual leverage
            if current_leverage > max_leverage:
                result.leverage_valid = False
                result.errors.append(f"Leverage limit exceeded: {current_leverage}")

    async def _calculate_risk_score(self, request: TradeRiskValidationRequest, account: Account, result: RiskValidationResult) -> Decimal:
        """Calculate overall risk score (0-100)"""
        score = Decimal('0')
        
        # Add points for each risk factor
        if not result.position_size_valid:
            score += Decimal('20')
        if not result.daily_loss_valid:
            score += Decimal('25')
        if not result.drawdown_valid:
            score += Decimal('30')
        if not result.exposure_valid:
            score += Decimal('15')
        if not result.leverage_valid:
            score += Decimal('10')

        return min(score, Decimal('100'))

    def _determine_risk_status(self, risk_score: Decimal, error_count: int) -> RiskStatus:
        """Determine risk status based on score and errors"""
        if error_count > 0:
            return RiskStatus.BREACH
        elif risk_score >= 75:
            return RiskStatus.CRITICAL
        elif risk_score >= 50:
            return RiskStatus.WARNING
        else:
            return RiskStatus.SAFE

    async def _calculate_account_metrics(self, account: Account) -> Dict:
        """Calculate comprehensive account metrics"""
        # This would calculate real metrics from account data
        return {
            'equity': account.equity,
            'balance': account.balance,
            'margin_used': Decimal('0'),
            'margin_free': account.equity,
            'margin_level': Decimal('100'),
            'current_drawdown': Decimal('0'),
            'max_drawdown': Decimal('0'),
            'daily_pnl': Decimal('0'),
            'unrealized_pnl': Decimal('0'),
            'realized_pnl': Decimal('0'),
            'total_positions': 0,
            'long_positions': 0,
            'short_positions': 0,
            'total_exposure': Decimal('0'),
            'risk_score': Decimal('0'),
            'risk_status': RiskStatus.SAFE
        }

    async def _check_risk_events(self, account_id: str, metrics: AccountMetrics):
        """Check for risk events and create alerts"""
        try:
            # Get risk limits
            risk_limits = await self.get_risk_limits(account_id)
            
            for limit in risk_limits:
                # Check drawdown limits
                if limit.limit_type == RiskLimitType.DRAWDOWN and limit.max_drawdown_percent:
                    if metrics.current_drawdown > limit.max_drawdown_percent:
                        await self._create_risk_event(
                            account_id, limit, RiskStatus.BREACH,
                            metrics.current_drawdown, limit.max_drawdown_percent,
                            "Drawdown limit exceeded"
                        )
                
                # Check daily loss limits
                elif limit.limit_type == RiskLimitType.DAILY_LOSS and limit.max_daily_loss:
                    if metrics.daily_pnl < -limit.max_daily_loss:
                        await self._create_risk_event(
                            account_id, limit, RiskStatus.BREACH,
                            abs(metrics.daily_pnl), limit.max_daily_loss,
                            "Daily loss limit exceeded"
                        )

        except Exception as e:
            self.logger.error(f"Error checking risk events: {str(e)}")

    async def _create_risk_event(
        self, 
        account_id: str, 
        risk_limit: RiskLimits, 
        status: RiskStatus,
        current_value: Decimal, 
        limit_value: Decimal, 
        message: str
    ):
        """Create a risk event record"""
        try:
            risk_event = RiskEvent(
                account_id=account_id,
                risk_limit_id=risk_limit.id,
                event_type=risk_limit.limit_type,
                risk_status=status,
                current_value=current_value,
                limit_value=limit_value,
                breach_amount=current_value - limit_value if current_value > limit_value else None,
                message=message,
                severity=3 if status == RiskStatus.BREACH else 2
            )
            
            self.db.add(risk_event)
            self.db.commit()
            
            self.logger.warning(f"Risk event created: {message} for account {account_id}")
            
        except Exception as e:
            self.logger.error(f"Error creating risk event: {str(e)}")

    async def _cancel_pending_orders(self, account_id: str) -> int:
        """Cancel pending orders for account (placeholder)"""
        # This would interface with MT5 to cancel actual orders
        # For now, return a placeholder count
        return 0

    # Additional Risk Management Methods
    async def get_account_metrics(self, account_id: str) -> Optional[AccountMetrics]:
        """Get latest account metrics"""
        return self.db.query(AccountMetrics).filter(
            AccountMetrics.account_id == account_id
        ).order_by(desc(AccountMetrics.calculation_time)).first()

    async def get_risk_events(
        self, 
        account_id: str, 
        limit: int = 50, 
        resolved: Optional[bool] = None
    ) -> List[RiskEvent]:
        """Get risk events for account"""
        query = self.db.query(RiskEvent).filter(RiskEvent.account_id == account_id)
        
        if resolved is not None:
            query = query.filter(RiskEvent.is_resolved == resolved)
        
        return query.order_by(desc(RiskEvent.created_at)).limit(limit).all()

    async def resolve_risk_event(self, event_id: int, resolution_note: str = None) -> RiskEvent:
        """Mark risk event as resolved"""
        risk_event = self.db.query(RiskEvent).filter(RiskEvent.id == event_id).first()
        if not risk_event:
            raise ValidationException(f"Risk event {event_id} not found")
        
        risk_event.is_resolved = True
        risk_event.resolution_time = datetime.utcnow()
        if resolution_note:
            risk_event.message += f" | Resolution: {resolution_note}"
        
        self.db.commit()
        self.db.refresh(risk_event)
        
        return risk_event

    async def get_daily_risk_summary(self, account_id: str, summary_date: date) -> Optional[DailyRiskSummary]:
        """Get daily risk summary for specific date"""
        return self.db.query(DailyRiskSummary).filter(
            and_(
                DailyRiskSummary.account_id == account_id,
                DailyRiskSummary.summary_date == summary_date
            )
        ).first()

    async def create_daily_risk_summary(self, account_id: str, summary_date: date) -> DailyRiskSummary:
        """Create daily risk summary"""
        try:
            # Get account metrics for the day
            account = self.db.query(Account).filter(Account.account_id == account_id).first()
            if not account:
                raise ValidationException(f"Account {account_id} not found")

            # Calculate daily metrics (simplified)
            summary_data = {
                'account_id': account_id,
                'summary_date': summary_date,
                'starting_equity': account.balance,  # Simplified
                'ending_equity': account.equity,
                'daily_pnl': account.equity - account.balance,
                'daily_return_percent': ((account.equity - account.balance) / account.balance * 100) if account.balance > 0 else Decimal('0'),
                'max_drawdown': Decimal('0'),  # Would calculate from intraday data
                'max_exposure': Decimal('0'),  # Would calculate from positions
                'avg_position_size': Decimal('0'),  # Would calculate from trades
                'max_position_size': Decimal('0'),  # Would calculate from trades
                'total_trades': 0,  # Would count actual trades
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': Decimal('0'),
                'risk_events_count': 0,  # Would count actual events
                'limit_breaches': 0,
                'emergency_stops': 0
            }

            summary = DailyRiskSummary(**summary_data)
            self.db.add(summary)
            self.db.commit()
            self.db.refresh(summary)

            return summary

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error creating daily risk summary: {str(e)}")
            raise

    async def calculate_portfolio_var(
        self, 
        account_id: str, 
        confidence_level: Decimal = Decimal('0.95'),
        time_horizon: int = 1
    ) -> Decimal:
        """Calculate Value at Risk for portfolio"""
        try:
            # This is a simplified VaR calculation
            # In practice, would use historical simulation, Monte Carlo, or parametric methods
            
            # Get current positions (simplified)
            account = self.db.query(Account).filter(Account.account_id == account_id).first()
            if not account:
                return Decimal('0')

            # Simplified VaR calculation based on account equity and assumed volatility
            portfolio_value = account.equity
            assumed_daily_volatility = Decimal('0.02')  # 2% daily volatility assumption
            
            # VaR = Portfolio Value * Volatility * Z-score
            # For 95% confidence, Z-score ≈ 1.645
            z_score = Decimal('1.645') if confidence_level == Decimal('0.95') else Decimal('2.33')
            
            var_amount = portfolio_value * assumed_daily_volatility * z_score * Decimal(str(time_horizon ** 0.5))
            
            return var_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        except Exception as e:
            self.logger.error(f"Error calculating VaR: {str(e)}")
            return Decimal('0')

    async def get_position_risks(self, account_id: str) -> List[PositionRisk]:
        """Get position-level risk metrics"""
        return self.db.query(PositionRisk).filter(
            PositionRisk.account_id == account_id
        ).order_by(desc(PositionRisk.last_updated)).all()

    async def update_position_risk(
        self, 
        account_id: str, 
        position_ticket: str, 
        symbol: str,
        volume: Decimal,
        open_price: Decimal,
        current_price: Decimal,
        unrealized_pnl: Decimal
    ) -> PositionRisk:
        """Update or create position risk metrics"""
        try:
            # Find existing position risk record
            position_risk = self.db.query(PositionRisk).filter(
                and_(
                    PositionRisk.account_id == account_id,
                    PositionRisk.position_ticket == position_ticket
                )
            ).first()

            # Calculate risk metrics
            position_value = volume * current_price
            
            # Get account equity for risk percentage calculation
            account = self.db.query(Account).filter(Account.account_id == account_id).first()
            account_equity = account.equity if account else Decimal('10000')  # Default fallback
            
            risk_percent = (abs(unrealized_pnl) / account_equity * 100) if account_equity > 0 else Decimal('0')

            if position_risk:
                # Update existing record
                position_risk.volume = volume
                position_risk.current_price = current_price
                position_risk.unrealized_pnl = unrealized_pnl
                position_risk.position_value = position_value
                position_risk.risk_percent = risk_percent
                position_risk.last_updated = datetime.utcnow()
            else:
                # Create new record
                position_risk = PositionRisk(
                    account_id=account_id,
                    position_ticket=position_ticket,
                    symbol=symbol,
                    volume=volume,
                    open_price=open_price,
                    current_price=current_price,
                    unrealized_pnl=unrealized_pnl,
                    position_value=position_value,
                    risk_amount=abs(unrealized_pnl),
                    risk_percent=risk_percent,
                    position_age_hours=0,  # Would calculate actual age
                    last_updated=datetime.utcnow()
                )
                self.db.add(position_risk)

            self.db.commit()
            self.db.refresh(position_risk)
            
            return position_risk

        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating position risk: {str(e)}")
            raise


# Alias for backward compatibility
RiskService = RiskManagementService
