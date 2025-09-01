"""
Logging configuration for the MT5 Trading System.
Provides structured logging with different levels and formatters.
"""

import logging
import logging.config
import sys
import json
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
import traceback

from app.core.config import settings


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, 'request_id'):
            log_entry['request_id'] = record.request_id
        if hasattr(record, 'user_id'):
            log_entry['user_id'] = record.user_id
        if hasattr(record, 'account_id'):
            log_entry['account_id'] = record.account_id
        if hasattr(record, 'trade_id'):
            log_entry['trade_id'] = record.trade_id
        if hasattr(record, 'symbol'):
            log_entry['symbol'] = record.symbol
        if hasattr(record, 'execution_time'):
            log_entry['execution_time'] = record.execution_time
        if hasattr(record, 'error_code'):
            log_entry['error_code'] = record.error_code
        
        # Add exception information if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        return json.dumps(log_entry, ensure_ascii=False)


class TradingLoggerAdapter(logging.LoggerAdapter):
    """Custom logger adapter for trading-specific context."""
    
    def __init__(self, logger: logging.Logger, extra: Dict[str, Any] = None):
        super().__init__(logger, extra or {})
    
    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
        """Process log message with extra context."""
        if 'extra' not in kwargs:
            kwargs['extra'] = {}
        kwargs['extra'].update(self.extra)
        return msg, kwargs
    
    def trade_event(self, message: str, trade_id: str = None, symbol: str = None, 
                   account_id: str = None, **kwargs):
        """Log trading-specific events."""
        extra = {
            'trade_id': trade_id,
            'symbol': symbol,
            'account_id': account_id,
            **kwargs
        }
        self.info(message, extra=extra)
    
    def performance_log(self, operation: str, execution_time: float, **kwargs):
        """Log performance metrics."""
        extra = {
            'operation': operation,
            'execution_time': execution_time,
            **kwargs
        }
        self.info(f"Performance: {operation} completed in {execution_time:.3f}s", extra=extra)
    
    def error_with_context(self, message: str, error_code: str = None, 
                          request_id: str = None, **kwargs):
        """Log errors with additional context."""
        extra = {
            'error_code': error_code,
            'request_id': request_id,
            **kwargs
        }
        self.error(message, extra=extra)


def setup_logging(log_level: str = "INFO", log_format: str = "json") -> None:
    """
    Setup logging configuration for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Format type ('json' or 'standard')
    """
    
    # Create logs directory if it doesn't exist (handle permission errors gracefully)
    log_dir = Path("logs")
    try:
        log_dir.mkdir(exist_ok=True)
        use_file_logging = True
    except PermissionError:
        # If we can't create logs directory, disable file logging
        use_file_logging = False
        print("Warning: Cannot create logs directory, file logging disabled")
    
    # Configure formatters
    formatters = {
        'json': {
            '()': 'app.core.logging.JSONFormatter',
        },
        'standard': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S'
        },
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(funcName)s:%(lineno)d - %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S'
        }
    }
    
    # Configure handlers
    handlers = {
        'console': {
            'class': 'logging.StreamHandler',
            'level': log_level,
            'formatter': log_format,
            'stream': sys.stdout
        },
        'file_info': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': log_format,
            'filename': 'logs/trading_system.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'encoding': 'utf8'
        },
        'file_error': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'ERROR',
            'formatter': log_format,
            'filename': 'logs/trading_system_errors.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 10,
            'encoding': 'utf8'
        },
        'file_trading': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': log_format,
            'filename': 'logs/trading_events.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 20,
            'encoding': 'utf8'
        },
        'file_performance': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'formatter': log_format,
            'filename': 'logs/performance.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'encoding': 'utf8'
        }
    }
    
    # Configure loggers based on file logging availability
    if use_file_logging:
        loggers = {
            'app': {
                'level': log_level,
                'handlers': ['console', 'file_info', 'file_error'],
                'propagate': False
            },
            'app.trading': {
                'level': 'INFO',
                'handlers': ['console', 'file_trading'],
                'propagate': False
            },
            'app.performance': {
                'level': 'INFO',
                'handlers': ['file_performance'],
                'propagate': False
            },
            'sqlalchemy.engine': {
                'level': 'WARNING',
                'handlers': ['console', 'file_info'],
                'propagate': False
            },
            'uvicorn': {
                'level': 'INFO',
                'handlers': ['console', 'file_info'],
                'propagate': False
            },
            'uvicorn.access': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            }
        }
        root_handlers = ['console', 'file_info', 'file_error']
    else:
        # Only use console handlers if file logging is not available
        loggers = {
            'app': {
                'level': log_level,
                'handlers': ['console'],
                'propagate': False
            },
            'app.trading': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'app.performance': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'sqlalchemy.engine': {
                'level': 'WARNING',
                'handlers': ['console'],
                'propagate': False
            },
            'uvicorn': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'uvicorn.access': {
                'level': 'INFO',
                'handlers': ['console'],
                'propagate': False
            }
        }
        root_handlers = ['console']
        # Remove file handlers from handlers dict
        handlers = {k: v for k, v in handlers.items() if not k.startswith('file_')}
    
    # Build logging configuration
    logging_config = {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': formatters,
        'handlers': handlers,
        'loggers': loggers,
        'root': {
            'level': log_level,
            'handlers': root_handlers
        }
    }
    
    # Apply configuration
    logging.config.dictConfig(logging_config)
    
    # Log startup message
    logger = logging.getLogger('app')
    logger.info(f"Logging configured - Level: {log_level}, Format: {log_format}")


def get_logger(name: str, extra_context: Dict[str, Any] = None) -> TradingLoggerAdapter:
    """
    Get a logger with trading-specific adapter.
    
    Args:
        name: Logger name
        extra_context: Additional context to include in all log messages
    
    Returns:
        TradingLoggerAdapter instance
    """
    logger = logging.getLogger(name)
    return TradingLoggerAdapter(logger, extra_context or {})


def get_trading_logger(account_id: str = None, user_id: str = None) -> TradingLoggerAdapter:
    """
    Get a logger specifically for trading operations.
    
    Args:
        account_id: Trading account ID
        user_id: User ID
    
    Returns:
        TradingLoggerAdapter configured for trading
    """
    extra_context = {}
    if account_id:
        extra_context['account_id'] = account_id
    if user_id:
        extra_context['user_id'] = user_id
    
    return get_logger('app.trading', extra_context)


def get_performance_logger() -> TradingLoggerAdapter:
    """Get a logger specifically for performance metrics."""
    return get_logger('app.performance')


class LoggingMiddleware:
    """Middleware for request/response logging."""
    
    def __init__(self, app):
        self.app = app
        self.logger = get_logger('app.middleware')
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        import time
        import uuid
        
        # Generate request ID
        request_id = str(uuid.uuid4())
        
        # Log request start
        start_time = time.time()
        self.logger.info(
            f"Request started: {scope['method']} {scope['path']}",
            extra={
                'request_id': request_id,
                'method': scope['method'],
                'path': scope['path'],
                'query_string': scope.get('query_string', b'').decode(),
                'client': scope.get('client', ['unknown', 0])[0]
            }
        )
        
        # Add request ID to scope for use in endpoints
        scope['request_id'] = request_id
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                # Log response
                execution_time = time.time() - start_time
                status_code = message["status"]
                
                log_level = logging.INFO
                if status_code >= 400:
                    log_level = logging.WARNING
                if status_code >= 500:
                    log_level = logging.ERROR
                
                self.logger.log(
                    log_level,
                    f"Request completed: {scope['method']} {scope['path']} - {status_code}",
                    extra={
                        'request_id': request_id,
                        'method': scope['method'],
                        'path': scope['path'],
                        'status_code': status_code,
                        'execution_time': execution_time,
                        'client': scope.get('client', ['unknown', 0])[0]
                    }
                )
            
            await send(message)
        
        await self.app(scope, receive, send_wrapper)


# Context managers for structured logging
class LogContext:
    """Context manager for adding structured logging context."""
    
    def __init__(self, logger: TradingLoggerAdapter, **context):
        self.logger = logger
        self.context = context
        self.original_extra = logger.extra.copy()
    
    def __enter__(self):
        self.logger.extra.update(self.context)
        return self.logger
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logger.extra = self.original_extra


class PerformanceContext:
    """Context manager for performance logging."""
    
    def __init__(self, logger: TradingLoggerAdapter, operation: str, **context):
        self.logger = logger
        self.operation = operation
        self.context = context
        self.start_time = None
    
    def __enter__(self):
        import time
        self.start_time = time.time()
        self.logger.info(f"Starting operation: {self.operation}", extra=self.context)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        import time
        execution_time = time.time() - self.start_time
        
        if exc_type is None:
            self.logger.performance_log(self.operation, execution_time, **self.context)
        else:
            self.logger.error(
                f"Operation failed: {self.operation} after {execution_time:.3f}s",
                extra={
                    'operation': self.operation,
                    'execution_time': execution_time,
                    'error_type': exc_type.__name__,
                    'error_message': str(exc_val),
                    **self.context
                }
            )


# Utility functions
def log_trade_event(logger: TradingLoggerAdapter, event_type: str, trade_data: Dict[str, Any]):
    """Log a trading event with structured data."""
    logger.trade_event(
        f"Trade event: {event_type}",
        trade_id=trade_data.get('trade_id'),
        symbol=trade_data.get('symbol'),
        account_id=trade_data.get('account_id'),
        event_type=event_type,
        **trade_data
    )


def log_api_error(logger: TradingLoggerAdapter, error: Exception, request_id: str = None, **context):
    """Log API errors with full context."""
    logger.error_with_context(
        f"API Error: {str(error)}",
        error_code=getattr(error, 'error_code', None),
        request_id=request_id,
        error_type=type(error).__name__,
        **context
    )


def log_database_operation(logger: TradingLoggerAdapter, operation: str, table: str, 
                          execution_time: float, **context):
    """Log database operations with performance metrics."""
    logger.performance_log(
        f"db_{operation}_{table}",
        execution_time,
        operation=operation,
        table=table,
        **context
    )
