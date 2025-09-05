# MT5 Trading System - API Documentation

## Overview

The MT5 Trading System provides a comprehensive RESTful API built with FastAPI, offering high-performance endpoints for trading operations, risk management, analytics, and system administration.

**Base URL**: `http://localhost:8000`  
**API Version**: v1  
**Documentation**: `http://localhost:8000/docs` (Interactive Swagger UI)  
**OpenAPI Spec**: `http://localhost:8000/openapi.json`

---

## Table of Contents

1. [Authentication](#authentication)
2. [API Structure](#api-structure)
3. [Common Patterns](#common-patterns)
4. [Health & System](#health--system)
5. [Trading Endpoints](#trading-endpoints)
6. [Account Management](#account-management)
7. [Risk Management](#risk-management)
8. [Performance Analytics](#performance-analytics)
9. [Market Data](#market-data)
10. [WebSocket API](#websocket-api)
11. [Error Handling](#error-handling)
12. [Rate Limiting](#rate-limiting)
13. [Examples](#examples)

---

## Authentication

### API Key Authentication
```http
GET /api/v1/trading/positions
Authorization: Bearer your-api-key-here
X-API-Key: your-api-key-here
```

### JWT Token Authentication
```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure-password"
}
```

**Response:**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### Using JWT Tokens
```http
GET /api/v1/trading/positions
Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
```

---

## API Structure

### Base URL Structure
```
https://api.trading-system.com/api/v1/{category}/{resource}
```

### Categories
- **health**: System health and status
- **auth**: Authentication and authorization
- **trading**: Trade execution and management
- **accounts**: Account information and management
- **risk**: Risk management and calculations
- **advanced-risk**: Advanced risk analytics
- **performance**: Performance analytics and reporting
- **market-data**: Market data and price feeds
- **strategy**: Trading strategy management
- **notifications**: Alerts and notifications
- **ml**: Machine learning features

---

## Common Patterns

### Standard Response Format
All API responses follow a consistent structure:

```json
{
  "success": true,
  "message": "Operation completed successfully",
  "timestamp": 1757098000.123,
  "request_id": "uuid-request-id",
  "data": {
    // Response data here
  }
}
```

### Error Response Format
```json
{
  "success": false,
  "message": "Error description",
  "timestamp": 1757098000.123,
  "request_id": "uuid-request-id",
  "error": {
    "code": "VALIDATION_ERROR",
    "details": "Specific error details"
  }
}
```

### Pagination
```json
{
  "data": [...],
  "total": 150,
  "page": 1,
  "per_page": 20,
  "total_pages": 8,
  "has_next": true,
  "has_prev": false
}
```

### Query Parameters
- **page**: Page number (default: 1)
- **per_page**: Items per page (default: 20, max: 100)
- **sort**: Sort field (e.g., "created_at")
- **order**: Sort order ("asc" or "desc")
- **filter**: JSON filter object

---

## Health & System

### System Health Check
```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-09-06T03:00:00Z",
  "version": "1.0.0",
  "uptime": 86400,
  "components": {
    "database": "healthy",
    "redis": "healthy",
    "mt5_connection": "connected"
  }
}
```

### Detailed Health Check
```http
GET /api/v1/health/detailed
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-09-06T03:00:00Z",
  "components": {
    "api": {
      "status": "healthy",
      "response_time": "12ms",
      "requests_per_second": 45.2
    },
    "database": {
      "status": "healthy",
      "connections": 15,
      "query_time": "3ms"
    },
    "redis": {
      "status": "healthy",
      "memory_usage": "45MB",
      "hit_rate": 0.95
    },
    "mt5_integration": {
      "status": "connected",
      "last_heartbeat": "2025-09-06T02:59:45Z",
      "active_connections": 2
    }
  }
}
```

### Basic Health (MT5 Heartbeat)
```http
POST /api/v1/health/basic
Content-Type: application/json

{
  "timestamp": 1757098000,
  "account": 12345,
  "server": "ICMarketsSC-Demo",
  "terminal": "MetaTrader 5",
  "ea_version": "1.00",
  "positions_count": 3,
  "orders_count": 1
}
```

---

## Trading Endpoints

### Get Trading Information
```http
GET /api/v1/trading/
```

**Response:**
```json
{
  "success": true,
  "data": {
    "service": "Trading API",
    "version": "1.0.0",
    "endpoints": {
      "trades": "/trades",
      "positions": "/positions",
      "orders": "/orders"
    },
    "status": "active"
  }
}
```

### Trades Management

#### List Trades
```http
GET /api/v1/trading/trades?page=1&per_page=20&symbol=EURUSD&status=open
```

**Query Parameters:**
- **account_id**: Filter by account ID
- **symbol**: Filter by trading symbol
- **status**: Filter by trade status (open, closed, cancelled)
- **order_type**: Filter by order type
- **start_date**: Start date filter (ISO 8601)
- **end_date**: End date filter (ISO 8601)

**Response:**
```json
{
  "success": true,
  "data": [
    {
      "id": "123e4567-e89b-12d3-a456-426614174000",
      "trade_id": "TRADE_20250906_030000_abc123",
      "account_id": "MT5_DEMO_12345",
      "symbol": "EURUSD",
      "order_type": "buy",
      "volume": "0.10",
      "open_price": "1.08500",
      "current_price": "1.08650",
      "stop_loss": "1.08000",
      "take_profit": "1.09000",
      "commission": "0.50",
      "swap": "0.00",
      "profit": "15.00",
      "status": "open",
      "opened_at": "2025-09-06T03:00:00Z",
      "created_at": "2025-09-06T03:00:00Z",
      "updated_at": "2025-09-06T03:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 20,
  "total_pages": 1
}
```

#### Create Trade
```http
POST /api/v1/trading/trades
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "symbol": "EURUSD",
  "order_type": "buy",
  "volume": "0.10",
  "open_price": "1.0850",
  "stop_loss": "1.0800",
  "take_profit": "1.0900",
  "comment": "API trade"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Trade created successfully",
  "data": {
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "trade_id": "TRADE_20250906_030000_abc123",
    "status": "open",
    "symbol": "EURUSD",
    "volume": "0.10",
    "open_price": "1.08500"
  }
}
```

#### Get Trade Details
```http
GET /api/v1/trading/trades/{trade_id}
```

#### Update Trade
```http
PUT /api/v1/trading/trades/{trade_id}
Content-Type: application/json

{
  "stop_loss": "1.0780",
  "take_profit": "1.0920"
}
```

#### Close Trade
```http
POST /api/v1/trading/trades/{trade_id}/close
Content-Type: application/json

{
  "close_price": "1.0875",
  "volume": "0.05"  // Optional: partial close
}
```

### Orders Management

#### List Orders
```http
GET /api/v1/trading/orders?status=pending
```

#### Create Order
```http
POST /api/v1/trading/orders
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "symbol": "GBPUSD",
  "order_type": "buy_limit",
  "volume": "0.20",
  "price": "1.2500",
  "stop_loss": "1.2450",
  "take_profit": "1.2600",
  "expiration": "2025-09-07T23:59:59Z"
}
```

#### Modify Order
```http
PUT /api/v1/trading/orders/{order_id}
Content-Type: application/json

{
  "price": "1.2480",
  "stop_loss": "1.2430",
  "expiration": "2025-09-08T23:59:59Z"
}
```

#### Cancel Order
```http
DELETE /api/v1/trading/orders/{order_id}
```

### Positions Management

#### List Positions
```http
GET /api/v1/trading/positions?account_id=MT5_DEMO_12345
```

#### Get Position Details
```http
GET /api/v1/trading/positions/{position_id}
```

#### Modify Position
```http
PUT /api/v1/trading/positions/{position_id}
Content-Type: application/json

{
  "stop_loss": "1.0780",
  "take_profit": "1.0920"
}
```

#### Close Position
```http
POST /api/v1/trading/positions/{position_id}/close
Content-Type: application/json

{
  "volume": "0.05"  // Optional: partial close
}
```

### Trading Status
```http
GET /api/v1/trading/status?account_id=MT5_DEMO_12345
```

**Response:**
```json
{
  "success": true,
  "trading_enabled": true,
  "market_status": "open",
  "mt5_connection": "connected",
  "active_trades": 5,
  "active_orders": 2,
  "active_positions": 3,
  "account_equity": 50000.00,
  "free_margin": 45000.00,
  "margin_level": 1000.0
}
```

### MT5 Integration Endpoints

#### Position Synchronization
```http
POST /api/v1/trading/positions/sync
Content-Type: application/json

{
  "timestamp": 1757098000,
  "magic_number": 12345,
  "positions": [
    {
      "ticket": 123456789,
      "symbol": "EURUSD",
      "type": 0,
      "volume": 0.10,
      "price_open": 1.0850,
      "price_current": 1.0865,
      "profit": 15.00,
      "swap": 0.00,
      "commission": 0.50,
      "comment": "API trade"
    }
  ]
}
```

#### Transaction Reporting
```http
POST /api/v1/trading/transactions
Content-Type: application/json

{
  "type": 1,
  "deal": 123456789,
  "order": 987654321,
  "symbol": "EURUSD",
  "volume": 0.10,
  "price": 1.0850,
  "timestamp": 1757098000,
  "magic_number": 12345,
  "retcode": 10009
}
```

#### Execution Results
```http
POST /api/v1/trading/execution-results
Content-Type: application/json

{
  "success": true,
  "ticket": 123456789,
  "price": 1.0850,
  "volume": 0.10,
  "error": "",
  "retcode": 10009,
  "timestamp": 1757098000,
  "magic_number": 12345
}
```

### Queue System

#### Add Trade to Queue
```http
POST /api/v1/trading/queue/add
Content-Type: application/json

{
  "symbol": "EURUSD",
  "order_type": 0,
  "volume": 0.10,
  "price": 1.0850,
  "stop_loss": 1.0800,
  "take_profit": 1.0900,
  "magic_number": 12345
}
```

#### Get Pending Trades
```http
GET /api/v1/trading/queue/pending?magic_number=12345
```

#### Mark Trade Complete
```http
POST /api/v1/trading/queue/complete
Content-Type: application/json

{
  "request_id": "uuid-request-id",
  "success": true,
  "error": "",
  "ticket": 123456789
}
```

#### Queue Status
```http
GET /api/v1/trading/queue/status
```

---

## Account Management

### List Accounts
```http
GET /api/v1/accounts/?page=1&per_page=20
```

### Create Account
```http
POST /api/v1/accounts/
Content-Type: application/json

{
  "account_login": "12345",
  "server": "ICMarketsSC-Demo",
  "company": "IC Markets",
  "broker": "ICMarkets",
  "account_type": "demo",
  "balance": 50000.00,
  "currency": "USD",
  "leverage": 500,
  "magic_number": 12345
}
```

### Get Account Details
```http
GET /api/v1/accounts/{account_id}
```

### Update Account
```http
PUT /api/v1/accounts/{account_id}
Content-Type: application/json

{
  "balance": 55000.00,
  "equity": 55250.00,
  "margin": 2500.00,
  "free_margin": 52750.00
}
```

### Account Synchronization
```http
POST /api/v1/accounts/sync
Content-Type: application/json

{
  "timestamp": 1757098000,
  "account_info": {
    "balance": 50000.00,
    "equity": 50250.00,
    "margin": 2500.00,
    "free_margin": 47750.00,
    "margin_level": 2010.0,
    "profit": 250.00,
    "currency": "USD",
    "leverage": 500,
    "company": "IC Markets",
    "server": "ICMarketsSC-Demo"
  },
  "magic_number": 12345,
  "positions_count": 3,
  "orders_count": 1
}
```

---

## Risk Management

### Basic Risk Endpoints

#### Calculate Position Size
```http
POST /api/v1/risk/position-size
Content-Type: application/json

{
  "account_equity": 50000.00,
  "risk_percent": 2.0,
  "entry_price": 1.0850,
  "stop_loss": 1.0800,
  "symbol": "EURUSD"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "position_size": 2.0,
    "risk_amount": 1000.00,
    "pip_value": 10.00,
    "pip_risk": 50,
    "method": "fixed_percent"
  }
}
```

#### Risk Validation
```http
POST /api/v1/risk/validate
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "symbol": "EURUSD",
  "volume": 0.50,
  "order_type": "buy",
  "entry_price": 1.0850,
  "stop_loss": 1.0800
}
```

### Advanced Risk Analytics

#### Calculate VaR
```http
POST /api/v1/advanced-risk/var/calculate
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "confidence_level": 0.95,
  "time_horizon": 1,
  "method": "historical"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "var_amount": 1250.00,
    "var_percentage": 2.5,
    "confidence_level": 0.95,
    "time_horizon": 1,
    "method": "historical",
    "expected_shortfall": 1875.00,
    "calculation_date": "2025-09-06T03:00:00Z"
  }
}
```

#### Component VaR
```http
POST /api/v1/advanced-risk/var/component
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "confidence_level": 0.95
}
```

#### Correlation Analysis
```http
POST /api/v1/advanced-risk/correlation/matrix
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "lookback_days": 30
}
```

#### Stress Testing
```http
POST /api/v1/advanced-risk/stress-test/scenario
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "scenario_name": "market_crash",
  "shocks": {
    "EURUSD": -0.05,
    "GBPUSD": -0.04,
    "USDJPY": 0.03
  }
}
```

---

## Performance Analytics

### Calculate Performance Metrics
```http
POST /api/v1/performance/metrics/calculate
Content-Type: application/json

{
  "account_id": "MT5_DEMO_12345",
  "start_date": "2025-01-01T00:00:00Z",
  "end_date": "2025-09-06T00:00:00Z",
  "benchmark": "SPY"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "total_return": 0.152,
    "annualized_return": 0.185,
    "volatility": 0.12,
    "sharpe_ratio": 1.54,
    "sortino_ratio": 2.18,
    "calmar_ratio": 4.73,
    "max_drawdown": 0.032,
    "win_rate": 0.685,
    "profit_factor": 2.14,
    "var_95": 0.025,
    "expected_shortfall": 0.038
  }
}
```

### Trade Analysis
```http
POST /api/v1/performance/trades/{trade_id}/analyze
```

### Performance Dashboard
```http
GET /api/v1/performance/dashboard/{account_id}
```

### Performance Reports
```http
GET /api/v1/performance/report/{account_id}?format=pdf&period=monthly
```

---

## Market Data

### Symbol Information
```http
GET /api/v1/market-data/symbols?search=EUR
```

### Market Sessions
```http
GET /api/v1/market-data/sessions
```

### Tick Data
```http
GET /api/v1/market-data/ticks/{symbol}?start_time=2025-09-06T00:00:00Z&end_time=2025-09-06T23:59:59Z
```

### OHLCV Data
```http
GET /api/v1/market-data/ohlcv/{symbol}?timeframe=H1&limit=100
```

### Price Alerts
```http
POST /api/v1/market-data/alerts
Content-Type: application/json

{
  "symbol": "EURUSD",
  "condition": "above",
  "price": 1.0900,
  "notification_channels": ["email", "webhook"]
}
```

---

## WebSocket API

### Connection
```javascript
const ws = new WebSocket('ws://localhost:8000/api/v1/ws/trading');

ws.onopen = function(event) {
    console.log('Connected to trading WebSocket');
};

ws.onmessage = function(event) {
    const data = JSON.parse(event.data);
    console.log('Received:', data);
};
```

### Market Data Stream
```javascript
const marketWs = new WebSocket('ws://localhost:8000/api/v1/ws/market-data');

// Subscribe to symbol
marketWs.send(JSON.stringify({
    action: 'subscribe',
    symbol: 'EURUSD',
    type: 'ticks'
}));
```

### Trading Updates
```javascript
const tradingWs = new WebSocket('ws://localhost:8000/api/v1/ws/trading');

// Receive real-time position updates
tradingWs.onmessage = function(event) {
    const update = JSON.parse(event.data);
    if (update.type === 'position_update') {
        console.log('Position updated:', update.data);
    }
};
```

---

## Error Handling

### HTTP Status Codes
- **200**: Success
- **201**: Created
- **400**: Bad Request
- **401**: Unauthorized
- **403**: Forbidden
- **404**: Not Found
- **422**: Unprocessable Entity
- **429**: Too Many Requests
- **500**: Internal Server Error

### Error Response Format
```json
{
  "success": false,
  "message": "Validation error",
  "timestamp": 1757098000.123,
  "request_id": "uuid-request-id",
  "error": {
    "code": "VALIDATION_ERROR",
    "details": [
      {
        "field": "volume",
        "message": "Volume must be greater than 0"
      }
    ]
  }
}
```

### Common Error Codes
- **VALIDATION_ERROR**: Request validation failed
- **AUTHENTICATION_ERROR**: Authentication required or failed
- **AUTHORIZATION_ERROR**: Insufficient permissions
- **RESOURCE_NOT_FOUND**: Requested resource not found
- **RATE_LIMIT_EXCEEDED**: Too many requests
- **MT5_CONNECTION_ERROR**: MT5 connection issue
- **INSUFFICIENT_MARGIN**: Not enough margin for trade
- **MARKET_CLOSED**: Market is closed for trading
- **INVALID_SYMBOL**: Trading symbol not available

---

## Rate Limiting

### Rate Limits by Endpoint Category
- **Authentication**: 5 requests per 5 minutes
- **Trading**: 100 requests per minute
- **Market Data**: 1000 requests per minute
- **Analytics**: 50 requests per minute
- **Default**: 200 requests per minute

### Rate Limit Headers
```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1757098060
Retry-After: 60
```

### Rate Limit Response
```json
{
  "success": false,
  "message": "Rate limit exceeded",
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "details": "Too many requests. Limit: 100 per 60 seconds",
    "retry_after": 60
  }
}
```

---

## Examples

### Complete Trading Workflow

#### 1. Authenticate
```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "trader@example.com", "password": "password"}'
```

#### 2. Check Account Status
```bash
curl -X GET "http://localhost:8000/api/v1/accounts/MT5_DEMO_12345" \
  -H "Authorization: Bearer your-jwt-token"
```

#### 3. Calculate Position Size
```bash
curl -X POST "http://localhost:8000/api/v1/risk/position-size" \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "account_equity": 50000.00,
    "risk_percent": 2.0,
    "entry_price": 1.0850,
    "stop_loss": 1.0800,
    "symbol": "EURUSD"
  }'
```

#### 4. Create Trade
```bash
curl -X POST "http://localhost:8000/api/v1/trading/trades" \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "MT5_DEMO_12345",
    "symbol": "EURUSD",
    "order_type": "buy",
    "volume": "0.10",
    "open_price": "1.0850",
    "stop_loss": "1.0800",
    "take_profit": "1.0900"
  }'
```

#### 5. Monitor Position
```bash
curl -X GET "http://localhost:8000/api/v1/trading/positions" \
  -H "Authorization: Bearer your-jwt-token"
```

#### 6. Close Position
```bash
curl -X POST "http://localhost:8000/api/v1/trading/positions/{position_id}/close" \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{"close_price": "1.0875"}'
```

### Python SDK Example
```python
import requests
import json

class TradingAPI:
    def __init__(self, base_url, api_key):
        self.base_url = base_url
        self.headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
    
    def create_trade(self, account_id, symbol, order_type, volume, 
                    open_price, stop_loss=None, take_profit=None):
        data = {
            'account_id': account_id,
            'symbol': symbol,
            'order_type': order_type,
            'volume': str(volume),
            'open_price': str(open_price)
        }
        
        if stop_loss:
            data['stop_loss'] = str(stop_loss)
        if take_profit:
            data['take_profit'] = str(take_profit)
        
        response = requests.post(
            f'{self.base_url}/api/v1/trading/trades',
            headers=self.headers,
            data=json.dumps(data)
        )
        
        return response.json()
    
    def get_positions(self, account_id=None):
        params = {}
        if account_id:
            params['account_id'] = account_id
        
        response = requests.get(
            f'{self.base_url}/api/v1/trading/positions',
            headers=self.headers,
            params=params
        )
        
        return response.json()

# Usage
api = TradingAPI('http://localhost:8000', 'your-api-key')

# Create a trade
trade = api.create_trade(
    account_id='MT5_DEMO_12345',
    symbol='EURUSD',
    order_type='buy',
    volume=0.10,
    open_price=1.0850,
    stop_loss=1.0800,
    take_profit=1.0900
)

print(f"Trade created: {trade['data']['trade_id']}")

# Get positions
positions = api.get_positions('MT5_DEMO_12345')
print(f"Active positions: {len(positions['data'])}")
```

---

## API Versioning

### Current Version: v1
- **Stable**: Production ready
- **Supported**: Long-term support
- **Breaking Changes**: None planned

### Future Versions
- **v2**: Planned for Q2 2026
- **Deprecation Policy**: 12 months notice for breaking changes
- **Migration Guide**: Provided for major version updates

---

## Support & Resources

### Interactive Documentation
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI Spec**: `http://localhost:8000/openapi.json`

### SDKs and Libraries
- **Python SDK**: Available on PyPI
- **JavaScript SDK**: Available on npm
- **Postman Collection**: Available for download

### Support Channels
- **GitHub Issues**: Bug reports and feature requests
- **Discord**: Real-time developer support
- **Email**: api-support@albarionics.com
- **Documentation**: Comprehensive guides and tutorials

---

*This API documentation is automatically updated with each release. For the latest version, visit our documentation portal.*

**Version**: 1.0.0  
**Last Updated**: September 6, 2025  
**Next Review**: October 6, 2025
