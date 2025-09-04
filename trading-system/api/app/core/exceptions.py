"""
Custom exceptions for the MT5 Trading System.
Provides structured error handling with specific exception types.
"""

from typing import Optional, Dict, Any


class TradingSystemException(Exception):
    """Base exception for all trading system errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)


class ValidationException(TradingSystemException):
    """Raised when input validation fails."""
    pass


class RiskLimitExceededException(TradingSystemException):
    """Raised when risk management limits are exceeded."""
    pass


class ExecutionException(TradingSystemException):
    """Raised when trade execution fails."""
    pass


class ConnectivityException(TradingSystemException):
    """Raised when MT5 connection issues occur."""
    pass


class InsufficientFundsException(TradingSystemException):
    """Raised when account has insufficient funds for trade."""
    pass


class InvalidSymbolException(TradingSystemException):
    """Raised when trading symbol is invalid or not available."""
    pass


class MarketClosedException(TradingSystemException):
    """Raised when attempting to trade during market closure."""
    pass


class PositionNotFoundException(TradingSystemException):
    """Raised when referenced position cannot be found."""
    pass


class OrderNotFoundException(TradingSystemException):
    """Raised when referenced order cannot be found."""
    pass


class AccountNotFoundException(TradingSystemException):
    """Raised when referenced account cannot be found."""
    pass


class AuthenticationException(TradingSystemException):
    """Raised when authentication fails."""
    pass


class AuthorizationException(TradingSystemException):
    """Raised when user lacks required permissions."""
    pass


class RateLimitExceededException(TradingSystemException):
    """Raised when API rate limits are exceeded."""
    pass


class DatabaseException(TradingSystemException):
    """Raised when database operations fail."""
    pass


class CacheException(TradingSystemException):
    """Raised when cache operations fail."""
    pass


class ConfigurationException(TradingSystemException):
    """Raised when configuration is invalid or missing."""
    pass


class ExternalServiceException(TradingSystemException):
    """Raised when external service calls fail."""
    pass


class DataQualityException(TradingSystemException):
    """Raised when data quality issues are detected."""
    pass


class TimeoutException(TradingSystemException):
    """Raised when operations timeout."""
    pass


class ConcurrencyException(TradingSystemException):
    """Raised when concurrency conflicts occur."""
    pass


class MLException(TradingSystemException):
    """Raised for ML model-related errors."""
    pass


class StrategyException(TradingSystemException):
    """Raised for strategy-related errors."""
    pass


# Exception factory functions
def create_validation_error(field: str, value: Any, message: str) -> ValidationException:
    """Create a validation exception with field details."""
    return ValidationException(
        f"Validation failed for field '{field}': {message}",
        details={"field": field, "value": value, "type": "validation_error"}
    )


def create_risk_limit_error(limit_type: str, current_value: float, limit_value: float) -> RiskLimitExceededException:
    """Create a risk limit exception with limit details."""
    return RiskLimitExceededException(
        f"Risk limit exceeded: {limit_type} ({current_value}) exceeds limit ({limit_value})",
        details={
            "limit_type": limit_type,
            "current_value": current_value,
            "limit_value": limit_value,
            "type": "risk_limit_error"
        }
    )


def create_execution_error(symbol: str, order_type: str, error_code: int, message: str) -> ExecutionException:
    """Create an execution exception with trade details."""
    return ExecutionException(
        f"Trade execution failed for {symbol} ({order_type}): {message}",
        details={
            "symbol": symbol,
            "order_type": order_type,
            "error_code": error_code,
            "type": "execution_error"
        }
    )


def create_connectivity_error(service: str, error_type: str, message: str) -> ConnectivityException:
    """Create a connectivity exception with service details."""
    return ConnectivityException(
        f"Connection failed to {service}: {message}",
        details={
            "service": service,
            "error_type": error_type,
            "type": "connectivity_error"
        }
    )


def create_insufficient_funds_error(required: float, available: float, currency: str) -> InsufficientFundsException:
    """Create an insufficient funds exception with balance details."""
    return InsufficientFundsException(
        f"Insufficient funds: required {required} {currency}, available {available} {currency}",
        details={
            "required": required,
            "available": available,
            "currency": currency,
            "type": "insufficient_funds_error"
        }
    )


def create_invalid_symbol_error(symbol: str, available_symbols: list = None) -> InvalidSymbolException:
    """Create an invalid symbol exception with symbol details."""
    return InvalidSymbolException(
        f"Invalid or unavailable symbol: {symbol}",
        details={
            "symbol": symbol,
            "available_symbols": available_symbols or [],
            "type": "invalid_symbol_error"
        }
    )


def create_market_closed_error(symbol: str, market_hours: Dict[str, Any] = None) -> MarketClosedException:
    """Create a market closed exception with market hours."""
    return MarketClosedException(
        f"Market is closed for symbol: {symbol}",
        details={
            "symbol": symbol,
            "market_hours": market_hours or {},
            "type": "market_closed_error"
        }
    )


def create_position_not_found_error(position_id: str, account_id: str) -> PositionNotFoundException:
    """Create a position not found exception."""
    return PositionNotFoundException(
        f"Position not found: {position_id} for account {account_id}",
        details={
            "position_id": position_id,
            "account_id": account_id,
            "type": "position_not_found_error"
        }
    )


def create_order_not_found_error(order_id: str, account_id: str) -> OrderNotFoundException:
    """Create an order not found exception."""
    return OrderNotFoundException(
        f"Order not found: {order_id} for account {account_id}",
        details={
            "order_id": order_id,
            "account_id": account_id,
            "type": "order_not_found_error"
        }
    )


def create_rate_limit_error(limit: int, window: int, retry_after: int) -> RateLimitExceededException:
    """Create a rate limit exception with retry information."""
    return RateLimitExceededException(
        f"Rate limit exceeded: {limit} requests per {window} seconds",
        details={
            "limit": limit,
            "window": window,
            "retry_after": retry_after,
            "type": "rate_limit_error"
        }
    )


def create_timeout_error(operation: str, timeout: float) -> TimeoutException:
    """Create a timeout exception with operation details."""
    return TimeoutException(
        f"Operation timed out: {operation} after {timeout} seconds",
        details={
            "operation": operation,
            "timeout": timeout,
            "type": "timeout_error"
        }
    )


# Exception mapping for HTTP status codes
EXCEPTION_STATUS_MAP = {
    ValidationException: 400,
    RiskLimitExceededException: 400,
    ExecutionException: 422,
    ConnectivityException: 503,
    InsufficientFundsException: 400,
    InvalidSymbolException: 400,
    MarketClosedException: 400,
    PositionNotFoundException: 404,
    OrderNotFoundException: 404,
    AccountNotFoundException: 404,
    AuthenticationException: 401,
    AuthorizationException: 403,
    RateLimitExceededException: 429,
    DatabaseException: 500,
    CacheException: 500,
    ConfigurationException: 500,
    ExternalServiceException: 503,
    DataQualityException: 422,
    TimeoutException: 408,
    ConcurrencyException: 409,
}


def get_exception_status_code(exception: TradingSystemException) -> int:
    """Get HTTP status code for exception type."""
    return EXCEPTION_STATUS_MAP.get(type(exception), 500)


def format_exception_response(exception: TradingSystemException, request_id: str = None) -> Dict[str, Any]:
    """Format exception as API response."""
    return {
        "success": False,
        "error": exception.__class__.__name__,
        "message": exception.message,
        "details": exception.details,
        "request_id": request_id,
        "timestamp": __import__("time").time(),
    }
