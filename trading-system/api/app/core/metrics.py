"""
Prometheus metrics configuration for the MT5 Trading System.
Provides comprehensive monitoring and observability.
"""

from prometheus_client import Counter, Histogram, Gauge, start_http_server, CollectorRegistry
from prometheus_client.multiprocess import MultiProcessCollector
from fastapi import Request, Response
import time
import logging
from typing import Dict, Any

from .config import settings

logger = logging.getLogger(__name__)

# Create custom registry for multiprocess support
REGISTRY = CollectorRegistry()

# Trading-specific metrics
trades_total = Counter(
    'trades_total', 
    'Total number of trades executed',
    ['status', 'symbol', 'order_type'],
    registry=REGISTRY
)

trade_execution_time = Histogram(
    'trade_execution_seconds',
    'Time taken to execute trades',
    ['symbol', 'order_type'],
    registry=REGISTRY
)

active_positions = Gauge(
    'active_positions_total',
    'Number of active trading positions',
    ['account_id', 'symbol'],
    registry=REGISTRY
)

account_balance = Gauge(
    'account_balance',
    'Account balance in base currency',
    ['account_id', 'broker'],
    registry=REGISTRY
)

account_equity = Gauge(
    'account_equity',
    'Account equity in base currency',
    ['account_id', 'broker'],
    registry=REGISTRY
)

daily_pnl = Gauge(
    'daily_pnl',
    'Daily profit and loss',
    ['account_id', 'symbol'],
    registry=REGISTRY
)

# API performance metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code'],
    registry=REGISTRY
)

http_request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint'],
    registry=REGISTRY
)

http_request_size = Histogram(
    'http_request_size_bytes',
    'HTTP request size in bytes',
    ['method', 'endpoint'],
    registry=REGISTRY
)

http_response_size = Histogram(
    'http_response_size_bytes',
    'HTTP response size in bytes',
    ['method', 'endpoint'],
    registry=REGISTRY
)

# System metrics
database_connections_active = Gauge(
    'database_connections_active',
    'Active database connections',
    registry=REGISTRY
)

database_connections_idle = Gauge(
    'database_connections_idle',
    'Idle database connections',
    registry=REGISTRY
)

redis_connections_active = Gauge(
    'redis_connections_active',
    'Active Redis connections',
    registry=REGISTRY
)

cache_hits_total = Counter(
    'cache_hits_total',
    'Total cache hits',
    ['cache_type'],
    registry=REGISTRY
)

cache_misses_total = Counter(
    'cache_misses_total',
    'Total cache misses',
    ['cache_type'],
    registry=REGISTRY
)

# Risk management metrics
risk_limit_breaches = Counter(
    'risk_limit_breaches_total',
    'Total risk limit breaches',
    ['limit_type', 'account_id'],
    registry=REGISTRY
)

position_size_violations = Counter(
    'position_size_violations_total',
    'Position size limit violations',
    ['account_id', 'symbol'],
    registry=REGISTRY
)

# MT5 integration metrics
mt5_requests_total = Counter(
    'mt5_requests_total',
    'Total requests to MT5',
    ['request_type', 'status'],
    registry=REGISTRY
)

mt5_response_time = Histogram(
    'mt5_response_time_seconds',
    'MT5 response time',
    ['request_type'],
    registry=REGISTRY
)

mt5_connection_errors = Counter(
    'mt5_connection_errors_total',
    'MT5 connection errors',
    ['error_type'],
    registry=REGISTRY
)

# WebSocket metrics
websocket_connections_active = Gauge(
    'websocket_connections_active',
    'Active WebSocket connections',
    registry=REGISTRY
)

websocket_messages_sent = Counter(
    'websocket_messages_sent_total',
    'WebSocket messages sent',
    ['message_type'],
    registry=REGISTRY
)

websocket_messages_received = Counter(
    'websocket_messages_received_total',
    'WebSocket messages received',
    ['message_type'],
    registry=REGISTRY
)


def init_metrics():
    """Initialize Prometheus metrics server."""
    if settings.METRICS_ENABLED:
        try:
            # Start metrics server on separate port
            start_http_server(settings.PROMETHEUS_PORT, registry=REGISTRY)
            logger.info(f"Metrics server started on port {settings.PROMETHEUS_PORT}")
        except Exception as e:
            logger.error(f"Failed to start metrics server: {e}")
            raise


class MetricsMiddleware:
    """FastAPI middleware for collecting HTTP metrics."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        # Extract request information
        method = scope["method"]
        path = scope["path"]
        
        # Skip metrics endpoint itself
        if path.startswith("/metrics"):
            await self.app(scope, receive, send)
            return
        
        start_time = time.time()
        
        # Wrap send to capture response information
        response_size = 0
        status_code = 500  # Default to error
        
        async def send_wrapper(message):
            nonlocal response_size, status_code
            
            if message["type"] == "http.response.start":
                status_code = message["status"]
            elif message["type"] == "http.response.body":
                response_size += len(message.get("body", b""))
            
            await send(message)
        
        # Process request
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as e:
            logger.error(f"Request processing error: {e}")
            status_code = 500
            raise
        finally:
            # Record metrics
            duration = time.time() - start_time
            
            # Normalize path for metrics (remove IDs, etc.)
            normalized_path = self._normalize_path(path)
            
            # Update metrics
            http_requests_total.labels(
                method=method,
                endpoint=normalized_path,
                status_code=status_code
            ).inc()
            
            http_request_duration.labels(
                method=method,
                endpoint=normalized_path
            ).observe(duration)
            
            if response_size > 0:
                http_response_size.labels(
                    method=method,
                    endpoint=normalized_path
                ).observe(response_size)
    
    def _normalize_path(self, path: str) -> str:
        """Normalize path for metrics to avoid high cardinality."""
        # Replace UUIDs and numeric IDs with placeholders
        import re
        
        # Replace UUIDs
        path = re.sub(
            r'/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',
            '/{uuid}',
            path,
            flags=re.IGNORECASE
        )
        
        # Replace numeric IDs
        path = re.sub(r'/\d+', '/{id}', path)
        
        return path


class TradingMetrics:
    """High-level trading metrics collection."""
    
    @staticmethod
    def record_trade_execution(
        symbol: str,
        order_type: str,
        status: str,
        execution_time: float
    ):
        """Record trade execution metrics."""
        trades_total.labels(
            status=status,
            symbol=symbol,
            order_type=order_type
        ).inc()
        
        if execution_time > 0:
            trade_execution_time.labels(
                symbol=symbol,
                order_type=order_type
            ).observe(execution_time)
    
    @staticmethod
    def update_account_metrics(
        account_id: str,
        broker: str,
        balance: float,
        equity: float
    ):
        """Update account-related metrics."""
        account_balance.labels(
            account_id=account_id,
            broker=broker
        ).set(balance)
        
        account_equity.labels(
            account_id=account_id,
            broker=broker
        ).set(equity)
    
    @staticmethod
    def update_position_count(account_id: str, symbol: str, count: int):
        """Update active position count."""
        active_positions.labels(
            account_id=account_id,
            symbol=symbol
        ).set(count)
    
    @staticmethod
    def record_risk_breach(limit_type: str, account_id: str):
        """Record risk limit breach."""
        risk_limit_breaches.labels(
            limit_type=limit_type,
            account_id=account_id
        ).inc()
    
    @staticmethod
    def record_mt5_request(request_type: str, status: str, response_time: float):
        """Record MT5 API request metrics."""
        mt5_requests_total.labels(
            request_type=request_type,
            status=status
        ).inc()
        
        if response_time > 0:
            mt5_response_time.labels(
                request_type=request_type
            ).observe(response_time)


class SystemMetrics:
    """System-level metrics collection."""
    
    @staticmethod
    def update_database_connections(active: int, idle: int):
        """Update database connection metrics."""
        database_connections_active.set(active)
        database_connections_idle.set(idle)
    
    @staticmethod
    def update_redis_connections(active: int):
        """Update Redis connection metrics."""
        redis_connections_active.set(active)
    
    @staticmethod
    def record_cache_hit(cache_type: str):
        """Record cache hit."""
        cache_hits_total.labels(cache_type=cache_type).inc()
    
    @staticmethod
    def record_cache_miss(cache_type: str):
        """Record cache miss."""
        cache_misses_total.labels(cache_type=cache_type).inc()
    
    @staticmethod
    def update_websocket_connections(count: int):
        """Update WebSocket connection count."""
        websocket_connections_active.set(count)
    
    @staticmethod
    def record_websocket_message(message_type: str, direction: str):
        """Record WebSocket message."""
        if direction == "sent":
            websocket_messages_sent.labels(message_type=message_type).inc()
        elif direction == "received":
            websocket_messages_received.labels(message_type=message_type).inc()


# Utility functions for custom metrics
def create_custom_counter(name: str, description: str, labels: list = None):
    """Create a custom counter metric."""
    return Counter(name, description, labels or [], registry=REGISTRY)


def create_custom_gauge(name: str, description: str, labels: list = None):
    """Create a custom gauge metric."""
    return Gauge(name, description, labels or [], registry=REGISTRY)


def create_custom_histogram(name: str, description: str, labels: list = None, buckets=None):
    """Create a custom histogram metric."""
    kwargs = {"registry": REGISTRY}
    if buckets:
        kwargs["buckets"] = buckets
    
    return Histogram(name, description, labels or [], **kwargs)


# Health check metrics
def get_metrics_health() -> Dict[str, Any]:
    """Get metrics system health information."""
    try:
        # Get basic metrics info
        return {
            "status": "healthy",
            "metrics_enabled": settings.METRICS_ENABLED,
            "prometheus_port": settings.PROMETHEUS_PORT,
            "registry_collectors": len(REGISTRY._collector_to_names),
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }
