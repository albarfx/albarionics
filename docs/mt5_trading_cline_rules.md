# MT5 ↔ Python Docker API Trading System - Cline Rules

## Project Overview
High-frequency automated trading system with MT5 Expert Advisor communicating with Python FastAPI backend via Docker containerization, featuring real-time risk management, multi-broker support, and advanced analytics.

## Architecture Components
- **MT5 Terminal**: MetaTrader 5 with custom Expert Advisor (EA)
- **Python FastAPI**: RESTful API with async processing and real-time analytics
- **Redis**: In-memory caching and pub/sub messaging
- **PostgreSQL**: Time-series data storage with market data optimization
- **Docker**: Multi-container orchestration with health monitoring
- **MQL5 EA**: Expert Advisor with fault-tolerant communication
- **WebSocket/HTTP**: Dual-protocol real-time communication
- **Prometheus/Grafana**: Metrics collection and visualization
- **ELK Stack**: Centralized logging and analysis

## Development Guidelines

### 1. Project Structure Standards
```
trading-system/
├── mt5/
│   ├── Experts/
│   │   ├── TradingBot.mq5
│   │   └── RiskManager.mq5
│   ├── Include/
│   │   ├── RestClient.mqh
│   │   ├── WebSocket.mqh
│   │   └── Utils.mqh
│   ├── Libraries/
│   └── Scripts/
│       └── MarketDataCollector.mq5
├── api/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   └── database.py
│   │   ├── models/
│   │   │   ├── trading.py
│   │   │   ├── market_data.py
│   │   │   └── risk.py
│   │   ├── routers/
│   │   │   ├── trading.py
│   │   │   ├── market_data.py
│   │   │   └── analytics.py
│   │   ├── services/
│   │   │   ├── trading_engine.py
│   │   │   ├── risk_manager.py
│   │   │   └── data_processor.py
│   │   ├── middleware/
│   │   │   ├── auth.py
│   │   │   ├── rate_limit.py
│   │   │   └── logging.py
│   │   └── utils/
│   ├── requirements.txt
│   ├── Dockerfile
│   └── alembic/
├── infrastructure/
│   ├── docker/
│   │   ├── docker-compose.yml
│   │   ├── docker-compose.prod.yml
│   │   └── .env.template
│   ├── k8s/
│   │   ├── namespace.yaml
│   │   ├── deployment.yaml
│   │   └── service.yaml
│   └── monitoring/
│       ├── prometheus.yml
│       └── grafana/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── load/
├── docs/
│   ├── api/
│   ├── architecture/
│   └── deployment/
├── scripts/
│   ├── setup/
│   ├── backup/
│   └── migration/
├── .github/
│   └── workflows/
└── config/
    ├── dev/
    ├── staging/
    └── prod/
```

### 2. Code Quality Standards

#### Python/FastAPI Rules
- **Always use type hints** for all function parameters and return types
- **Implement proper error handling** with custom exceptions and circuit breakers
- **Use Pydantic models** for request/response validation with custom validators
- **Follow async/await patterns** for all I/O operations with proper context management
- **Implement structured logging** with correlation IDs and trade tracking
- **Use dependency injection** for services and database connections
- **Never hardcode sensitive data** (API keys, passwords) - use HashiCorp Vault or AWS Secrets
- **Implement rate limiting** per endpoint with Redis-based counters
- **Use SQLAlchemy async** with connection pooling
- **Implement proper pagination** for large datasets
- **Use background tasks** for heavy computations (Celery/Redis)
- **Cache frequently accessed data** with TTL and cache invalidation strategies

#### MQL5 Rules
- **Use proper error handling** with GetLastError() checks and retry mechanisms
- **Implement timeout mechanisms** for HTTP requests with exponential backoff
- **Use structured logging** with Print() and Comment() including trade IDs
- **Follow MQL5 naming conventions** (CamelCase for functions, UPPER_CASE for constants)
- **Implement proper memory management** for arrays and objects with cleanup
- **Use enums** for constant values and states
- **Implement position sizing algorithms** with risk-based calculations
- **Use atomic operations** for critical sections to prevent race conditions
- **Implement heartbeat mechanism** for connection monitoring
- **Cache market data** locally to reduce API calls
- **Use proper symbol normalization** for multi-broker compatibility
- **Implement spread filtering** and slippage control

### 3. Communication Protocol Standards

#### API Endpoints Design
- **RESTful conventions**: GET for retrieval, POST for creation, PUT for updates
- **Consistent response format**:
  ```json
  {
    "success": true,
    "data": {},
    "message": "string",
    "timestamp": "ISO-8601"
  }
  ```
- **Proper HTTP status codes** (200, 201, 400, 401, 404, 500)
- **Rate limiting** implementation for API protection

#### WebSocket Standards
- **Connection heartbeat** every 30 seconds
- **Automatic reconnection** logic
- **Message queuing** for offline periods
- **JSON message format** with message types

### 4. Security Requirements

#### Authentication & Authorization
- **JWT tokens** for API authentication
- **API key validation** for MT5 EA requests
- **Request signing** for critical operations
- **IP whitelisting** for production environments

#### Data Protection
- **Encrypt sensitive data** at rest and in transit
- **Sanitize all inputs** to prevent injection attacks
- **Implement request validation** with Pydantic
- **Use HTTPS only** for production

### 5. Docker & Deployment Standards

#### Container Rules
- **Multi-stage builds** for optimized images
- **Non-root user** execution
- **Health checks** for all containers
- **Resource limits** (CPU, memory)
- **Environment-specific configs** via Docker Compose

#### Volume Management
- **Persistent storage** for logs and data
- **Backup strategies** for critical data
- **Log rotation** policies

### 6. Testing Requirements

#### Unit Testing
- **Minimum 80% code coverage** for Python code
- **Mock external dependencies** (MT5, databases)
- **Test both success and failure scenarios**
- **Use pytest** with async support

#### Integration Testing
- **Test API endpoints** with realistic payloads
- **Test MT5 EA communication** with mock servers
- **Test Docker container interactions**

### 7. Error Handling & Logging

#### Error Management
- **Custom exception classes** for different error types
- **Graceful degradation** when services are unavailable
- **Retry mechanisms** with exponential backoff
- **Circuit breaker pattern** for external services

#### Logging Standards
- **Structured logging** (JSON format)
- **Different log levels** (DEBUG, INFO, WARNING, ERROR)
- **Correlation IDs** for request tracking
- **Sensitive data masking**

### 8. Performance Guidelines

#### Optimization Rules
- **Database connection pooling**
- **Redis caching** for frequently accessed data
- **Async processing** for heavy computations
- **Batch operations** where possible
- **Monitor response times** and set SLAs

### 9. Development Workflow

#### Git Standards
- **Feature branch workflow**
- **Conventional commits** format
- **Pull request reviews** required
- **Automated testing** before merge

#### Code Review Checklist
- [ ] Type hints implemented
- [ ] Error handling present
- [ ] Tests written and passing
- [ ] Documentation updated
- [ ] Security considerations addressed
- [ ] Performance implications considered

### 10. Environment Management

#### Development Environment
- **Local Docker setup** with docker-compose
- **Environment variables** in .env files
- **Mock MT5 terminal** for testing
- **Hot reload** for development

#### Production Environment
- **Kubernetes deployment** or Docker Swarm
- **Load balancing** for API services
- **Monitoring and alerting** (Prometheus/Grafana)
- **Backup and disaster recovery** plans

### 11. Documentation Requirements

#### Code Documentation
- **Docstrings** for all functions and classes
- **API documentation** with OpenAPI/Swagger
- **Architecture diagrams** updated
- **Deployment guides** maintained

#### User Documentation
- **Installation instructions**
- **Configuration guides**
- **Troubleshooting sections**
- **API usage examples**

### 12. Monitoring & Observability

#### Metrics Collection
- **Trading performance metrics**
- **API response times**
- **Error rates and types**
- **Resource utilization**

#### Alerting Rules
- **High error rates** (>5% in 5 minutes)
- **API response time** (>2 seconds)
- **Container health** failures
- **Trading anomalies**

### 13. File-Specific Rules

#### When working on MQL5 files (.mq5, .mqh):
- Always check `GetLastError()` after MT5 API calls
- Implement proper string handling with StringLen() checks
- Use appropriate data types (datetime, double, int)
- Comment all magic numbers and constants

#### When working on Python files (.py):
- Use `async def` for all route handlers
- Implement proper exception handling with try-catch blocks
- Use `logging` module instead of print statements
- Validate inputs with Pydantic models

#### When working on Docker files:
- Use specific version tags, not `latest`
- Implement health checks
- Set appropriate user permissions
- Optimize layer caching

### 14. Common Patterns & Anti-Patterns

#### ✅ Do This:
```python
# Good: Proper async error handling
@app.post("/trades")
async def create_trade(trade: TradeRequest):
    try:
        result = await trading_service.execute_trade(trade)
        return {"success": True, "data": result}
    except TradingException as e:
        logger.error(f"Trading error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
```

#### ❌ Don't Do This:
```python
# Bad: No error handling, blocking calls
@app.post("/trades")
def create_trade(trade):
    result = trading_service.execute_trade(trade)  # Blocking!
    return result  # No error handling!
```

### 16. Risk Management & Trading Rules

#### Position Management
- **Maximum position size** validation before order execution
- **Portfolio-level risk limits** (max drawdown, exposure per symbol)
- **Real-time P&L monitoring** with automatic position closure triggers
- **Correlation analysis** to prevent over-concentration
- **Leverage limits** based on account equity and volatility

#### Order Management
- **Order validation pipeline** before MT5 submission
- **Slippage monitoring** and rejection of poor fills
- **Order timeout handling** with automatic cancellation
- **Partial fill management** and order amendment logic
- **Emergency order cancellation** system

#### Market Conditions
- **Volatility-based position sizing** using ATR or VIX
- **Spread filtering** to avoid trading in poor conditions
- **News event filtering** with economic calendar integration
- **Market hours validation** for different asset classes
- **Liquidity checks** before trade execution

### 17. Data Management & Analytics

#### Market Data Processing
- **Real-time tick data ingestion** with microsecond timestamps
- **OHLCV bar construction** with gap detection and filling
- **Data quality checks** for outliers and invalid prices
- **Multi-timeframe synchronization** for strategy calculations
- **Historical data backfill** procedures

#### Performance Analytics
- **Real-time strategy metrics** (Sharpe ratio, max drawdown, win rate)
- **Attribution analysis** for multi-strategy portfolios
- **Slippage and commission tracking** per broker/symbol
- **Trade lifecycle analysis** from signal to execution
- **Benchmark comparisons** and relative performance

### 18. High-Frequency Trading Optimizations

#### Latency Optimization
- **Direct market access** (DMA) configuration
- **Co-location considerations** for server placement
- **Network optimization** with dedicated connections
- **CPU affinity** for critical trading processes
- **Memory pre-allocation** to avoid garbage collection pauses

#### Order Routing
- **Smart order routing** across multiple venues
- **Liquidity detection** algorithms
- **Market making strategies** with inventory management
- **Arbitrage detection** and execution
- **Fill probability estimation** before order submission

### 19. Compliance & Audit

#### Regulatory Compliance
- **Trade reporting** to regulatory bodies (MiFID II, EMIR)
- **Best execution** documentation and reporting
- **Position limits** enforcement per regulation
- **Market abuse detection** algorithms
- **Client money segregation** if applicable

#### Audit Trail
- **Immutable trade logs** with cryptographic hashing
- **Decision audit trail** from signal to execution
- **Configuration change logging** with approval workflows
- **Access control logs** with user activity tracking
- **Data lineage** for all trading decisions

### 20. Disaster Recovery & Business Continuity

#### Failover Mechanisms
- **Hot-standby systems** with automatic failover
- **Database replication** across geographic locations
- **Order book recreation** procedures
- **Position reconciliation** after system recovery
- **Communication redundancy** (primary/backup connections)

#### Backup Strategies
- **Real-time data replication** to backup systems
- **Configuration backup** with version control
- **Database point-in-time recovery** capabilities
- **Trading state snapshots** for quick recovery
- **Disaster recovery testing** procedures

## Cline-Specific Instructions

### When Asked to Implement Features:
1. **Security assessment first** - analyze potential vulnerabilities
2. **Risk impact analysis** - consider trading and financial implications
3. **Performance profiling** - benchmark critical path operations
4. **Error scenario planning** - implement circuit breakers and fallbacks
5. **Compliance check** - ensure regulatory requirements are met
6. **Multi-environment testing** - validate across dev/staging/prod configs

### When Debugging Trading Issues:
1. **Trade lifecycle analysis** - track from signal to settlement
2. **Market condition correlation** - check if issues relate to volatility/spreads
3. **Latency measurement** - identify bottlenecks in execution path
4. **Position reconciliation** - verify MT5 vs database consistency
5. **Risk limit validation** - ensure all constraints are properly enforced
6. **Broker-specific behavior** - account for different execution models

### Advanced Code Generation Priorities:
1. **Financial accuracy first** - precise decimal handling, no floating-point errors
2. **Regulatory compliance** - build in audit trails and reporting
3. **Performance optimization** - minimize latency in critical paths
4. **Risk management** - fail-safe defaults, maximum protection
5. **Operational resilience** - graceful degradation and recovery
6. **Observability** - comprehensive metrics and alerting

### Trading-Specific Patterns:

#### ✅ Best Practices:
```python
# Proper decimal handling for financial calculations
from decimal import Decimal, ROUND_HALF_UP

async def calculate_position_size(
    account_equity: Decimal,
    risk_percent: Decimal,
    stop_loss_pips: int,
    pip_value: Decimal
) -> Decimal:
    """Calculate position size with precise decimal arithmetic."""
    risk_amount = account_equity * (risk_percent / Decimal('100'))
    stop_loss_amount = Decimal(str(stop_loss_pips)) * pip_value
    
    if stop_loss_amount <= 0:
        raise ValueError("Stop loss amount must be positive")
        
    position_size = risk_amount / stop_loss_amount
    return position_size.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
```

```mql5
// Proper order validation in MQL5
bool ValidateTradeRequest(MqlTradeRequest &request) {
    // Check account state
    if(AccountInfoDouble(ACCOUNT_MARGIN_FREE) < request.volume * MarketInfo(request.symbol, MODE_MARGINREQUIRED)) {
        Print("Insufficient margin for trade");
        return false;
    }
    
    // Validate symbol
    if(!SymbolSelect(request.symbol, true)) {
        Print("Symbol not available: ", request.symbol);
        return false;
    }
    
    // Check market hours
    if(!IsMarketOpen(request.symbol)) {
        Print("Market closed for symbol: ", request.symbol);
        return false;
    }
    
    return true;
}
```

#### ❌ Anti-Patterns to Avoid:
```python
# Bad: Float precision issues in financial calculations
def bad_position_size(equity, risk_percent, stop_pips):
    return (equity * risk_percent / 100) / stop_pips  # Float precision loss!

# Bad: No validation or error handling
async def bad_execute_trade(symbol, volume):
    return await broker.send_order(symbol, volume)  # No validation!
```

### Performance Benchmarking Standards:
- **Order execution**: < 50ms from signal to MT5 submission
- **Risk calculations**: < 10ms for position sizing
- **Market data processing**: < 5ms for tick-to-bar conversion
- **Database queries**: < 20ms for trade history lookups
- **API responses**: < 100ms for non-trading endpoints

### Mandatory Code Reviews For:
- **Order execution logic** - requires senior developer approval
- **Risk management changes** - requires risk manager approval  
- **Database schema changes** - requires DBA review
- **Configuration changes** - requires DevOps approval
- **Security-related code** - requires security team review

This enhanced rule set provides enterprise-grade standards for professional algorithmic trading system development with focus on risk management, compliance, and high-frequency trading considerations.