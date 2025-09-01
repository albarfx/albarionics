# System Patterns - MT5 ↔ Python Trading System

## Architecture Overview

### High-Level System Design
```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   MT5 Terminal  │◄──►│  Python FastAPI  │◄──►│   PostgreSQL    │
│   Expert Advisor│    │     Backend      │    │   Time-Series   │
└─────────────────┘    └──────────────────┘    │     Database    │
                                ▲               └─────────────────┘
                                │
                       ┌────────▼────────┐
                       │      Redis      │
                       │  Cache & PubSub │
                       └─────────────────┘
```

### Microservices Architecture
The system follows a microservices pattern with clear separation of concerns:

#### **Core Services**
1. **Trading Engine Service**: Order execution and position management
2. **Risk Management Service**: Real-time risk monitoring and controls
3. **Market Data Service**: Price feeds and historical data processing
4. **Analytics Service**: Performance calculations and reporting
5. **Notification Service**: Alerts and communication management
6. **Authentication Service**: User management and security

#### **Data Flow Architecture**
```
MT5 EA → HTTP/WebSocket → API Gateway → Service Mesh → Database Layer
   ▲                                                         │
   └─────────────── Response/Notifications ◄─────────────────┘
```

## Design Patterns

### 1. **Repository Pattern**
Abstracts data access logic for different entities:

```python
# Abstract base repository
class BaseRepository(ABC):
    @abstractmethod
    async def create(self, entity: BaseModel) -> BaseModel:
        pass
    
    @abstractmethod
    async def get_by_id(self, id: int) -> Optional[BaseModel]:
        pass

# Concrete implementations
class TradeRepository(BaseRepository):
    async def create(self, trade: Trade) -> Trade:
        # Database-specific implementation
        pass
    
    async def get_active_trades(self, account_id: str) -> List[Trade]:
        # Custom query methods
        pass
```

### 2. **Service Layer Pattern**
Business logic encapsulation with dependency injection:

```python
class TradingService:
    def __init__(
        self,
        trade_repo: TradeRepository,
        risk_service: RiskManagementService,
        market_data_service: MarketDataService
    ):
        self.trade_repo = trade_repo
        self.risk_service = risk_service
        self.market_data_service = market_data_service
    
    async def execute_trade(self, trade_request: TradeRequest) -> TradeResult:
        # Validate risk limits
        await self.risk_service.validate_trade(trade_request)
        
        # Get current market data
        market_data = await self.market_data_service.get_current_price(
            trade_request.symbol
        )
        
        # Execute trade logic
        trade = await self.trade_repo.create(trade_request.to_trade())
        
        return TradeResult(trade=trade, execution_price=market_data.price)
```

### 3. **Observer Pattern**
Event-driven architecture for real-time updates:

```python
class EventBus:
    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}
    
    def subscribe(self, event_type: str, callback: Callable):
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)
    
    async def publish(self, event_type: str, data: Any):
        if event_type in self._subscribers:
            for callback in self._subscribers[event_type]:
                await callback(data)

# Usage
event_bus.subscribe("trade_executed", risk_manager.update_exposure)
event_bus.subscribe("trade_executed", analytics_service.update_metrics)
event_bus.subscribe("trade_executed", notification_service.send_alert)
```

### 4. **Circuit Breaker Pattern**
Fault tolerance for external service calls:

```python
class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    async def call(self, func: Callable, *args, **kwargs):
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.timeout:
                self.state = "HALF_OPEN"
            else:
                raise CircuitBreakerOpenException()
        
        try:
            result = await func(*args, **kwargs)
            self.reset()
            return result
        except Exception as e:
            self.record_failure()
            raise e
```

### 5. **Strategy Pattern**
Pluggable trading strategies:

```python
class BaseStrategy(ABC):
    @abstractmethod
    async def generate_signals(
        self, 
        market_data: MarketData
    ) -> List[TradingSignal]:
        pass
    
    @abstractmethod
    def calculate_position_size(
        self, 
        signal: TradingSignal, 
        account_info: AccountInfo
    ) -> float:
        pass

class MovingAverageStrategy(BaseStrategy):
    def __init__(self, short_period: int = 10, long_period: int = 20):
        self.short_period = short_period
        self.long_period = long_period
    
    async def generate_signals(self, market_data: MarketData) -> List[TradingSignal]:
        # Strategy-specific logic
        pass

# Strategy factory
class StrategyFactory:
    @staticmethod
    def create_strategy(strategy_type: str, **params) -> BaseStrategy:
        strategies = {
            "moving_average": MovingAverageStrategy,
            "mean_reversion": MeanReversionStrategy,
            "momentum": MomentumStrategy
        }
        return strategies[strategy_type](**params)
```

## Communication Patterns

### 1. **Request-Response Pattern**
Synchronous communication for immediate operations:

```python
# FastAPI endpoint
@app.post("/api/v1/trades")
async def create_trade(
    trade_request: TradeRequest,
    trading_service: TradingService = Depends()
) -> TradeResponse:
    try:
        result = await trading_service.execute_trade(trade_request)
        return TradeResponse(success=True, data=result)
    except RiskLimitExceededException as e:
        raise HTTPException(status_code=400, detail=str(e))
```

### 2. **Publish-Subscribe Pattern**
Asynchronous communication for events:

```python
# Redis pub/sub implementation
class RedisEventBus:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def publish(self, channel: str, message: dict):
        await self.redis.publish(
            channel, 
            json.dumps(message, default=str)
        )
    
    async def subscribe(self, channel: str, callback: Callable):
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(channel)
        
        async for message in pubsub.listen():
            if message['type'] == 'message':
                data = json.loads(message['data'])
                await callback(data)
```

### 3. **WebSocket Pattern**
Real-time bidirectional communication:

```python
class WebSocketManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except ConnectionClosedOK:
                self.disconnect(connection)

# WebSocket endpoint
@app.websocket("/ws/market-data")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and send updates
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
```

## Data Patterns

### 1. **Time-Series Data Pattern**
Optimized storage for market data:

```sql
-- Partitioned table for tick data
CREATE TABLE tick_data (
    timestamp TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    bid DECIMAL(10,5) NOT NULL,
    ask DECIMAL(10,5) NOT NULL,
    volume BIGINT DEFAULT 0
) PARTITION BY RANGE (timestamp);

-- Indexes for fast queries
CREATE INDEX idx_tick_data_symbol_time ON tick_data (symbol, timestamp DESC);
CREATE INDEX idx_tick_data_time ON tick_data (timestamp DESC);
```

### 2. **CQRS Pattern**
Separate read and write models:

```python
# Command side (writes)
class CreateTradeCommand:
    def __init__(self, trade_data: TradeRequest):
        self.trade_data = trade_data

class TradeCommandHandler:
    async def handle(self, command: CreateTradeCommand) -> TradeResult:
        # Write to operational database
        trade = await self.trade_repo.create(command.trade_data)
        
        # Publish event for read model updates
        await self.event_bus.publish("trade_created", trade)
        
        return TradeResult(trade=trade)

# Query side (reads)
class TradeQueryService:
    async def get_trade_history(
        self, 
        account_id: str, 
        filters: TradeFilters
    ) -> List[TradeView]:
        # Read from optimized read database/cache
        return await self.read_repo.get_trades(account_id, filters)
```

### 3. **Event Sourcing Pattern**
Audit trail and state reconstruction:

```python
class TradeEvent(BaseModel):
    event_id: str
    event_type: str
    trade_id: str
    timestamp: datetime
    data: dict
    version: int

class EventStore:
    async def append_event(self, event: TradeEvent):
        # Store event in append-only log
        await self.event_repo.create(event)
        
        # Update snapshot if needed
        if event.version % 10 == 0:
            await self.create_snapshot(event.trade_id)
    
    async def get_events(self, trade_id: str, from_version: int = 0) -> List[TradeEvent]:
        return await self.event_repo.get_by_trade_id(trade_id, from_version)
    
    async def rebuild_state(self, trade_id: str) -> Trade:
        events = await self.get_events(trade_id)
        trade = Trade()
        
        for event in events:
            trade = trade.apply_event(event)
        
        return trade
```

## Security Patterns

### 1. **JWT Authentication Pattern**
Stateless authentication with refresh tokens:

```python
class JWTManager:
    def __init__(self, secret_key: str, algorithm: str = "HS256"):
        self.secret_key = secret_key
        self.algorithm = algorithm
    
    def create_access_token(
        self, 
        data: dict, 
        expires_delta: timedelta = timedelta(minutes=15)
    ) -> str:
        to_encode = data.copy()
        expire = datetime.utcnow() + expires_delta
        to_encode.update({"exp": expire, "type": "access"})
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(
        self, 
        data: dict, 
        expires_delta: timedelta = timedelta(days=7)
    ) -> str:
        to_encode = data.copy()
        expire = datetime.utcnow() + expires_delta
        to_encode.update({"exp": expire, "type": "refresh"})
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
```

### 2. **Rate Limiting Pattern**
API protection against abuse:

```python
class RateLimiter:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def is_allowed(
        self, 
        key: str, 
        limit: int, 
        window: int
    ) -> bool:
        current = await self.redis.get(key)
        
        if current is None:
            await self.redis.setex(key, window, 1)
            return True
        
        if int(current) >= limit:
            return False
        
        await self.redis.incr(key)
        return True

# Middleware implementation
class RateLimitMiddleware:
    async def __call__(self, request: Request, call_next):
        client_ip = request.client.host
        endpoint = request.url.path
        key = f"rate_limit:{client_ip}:{endpoint}"
        
        if not await rate_limiter.is_allowed(key, limit=100, window=60):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        response = await call_next(request)
        return response
```

## Error Handling Patterns

### 1. **Exception Hierarchy**
Structured error handling:

```python
class TradingSystemException(Exception):
    """Base exception for trading system"""
    pass

class ValidationException(TradingSystemException):
    """Input validation errors"""
    pass

class RiskLimitExceededException(TradingSystemException):
    """Risk management violations"""
    pass

class ExecutionException(TradingSystemException):
    """Trade execution failures"""
    pass

class ConnectivityException(TradingSystemException):
    """MT5 connection issues"""
    pass

# Global exception handler
@app.exception_handler(TradingSystemException)
async def trading_exception_handler(request: Request, exc: TradingSystemException):
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "error": exc.__class__.__name__,
            "message": str(exc),
            "timestamp": datetime.utcnow().isoformat()
        }
    )
```

### 2. **Retry Pattern**
Resilient external service calls:

```python
class RetryConfig:
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0

async def retry_with_backoff(
    func: Callable,
    config: RetryConfig,
    *args,
    **kwargs
):
    last_exception = None
    
    for attempt in range(config.max_attempts):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            last_exception = e
            
            if attempt == config.max_attempts - 1:
                break
            
            delay = min(
                config.base_delay * (config.exponential_base ** attempt),
                config.max_delay
            )
            await asyncio.sleep(delay)
    
    raise last_exception
```

## Performance Patterns

### 1. **Connection Pooling**
Efficient database connections:

```python
class DatabaseManager:
    def __init__(self, database_url: str):
        self.engine = create_async_engine(
            database_url,
            pool_size=20,
            max_overflow=30,
            pool_pre_ping=True,
            pool_recycle=3600
        )
        self.session_factory = async_sessionmaker(
            self.engine,
            expire_on_commit=False
        )
    
    async def get_session(self) -> AsyncSession:
        async with self.session_factory() as session:
            yield session
```

### 2. **Caching Pattern**
Multi-level caching strategy:

```python
class CacheManager:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        self.local_cache = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def get(self, key: str) -> Optional[Any]:
        # L1: Local cache
        if key in self.local_cache:
            value, expiry = self.local_cache[key]
            if time.time() < expiry:
                return value
            else:
                del self.local_cache[key]
        
        # L2: Redis cache
        cached_value = await self.redis.get(key)
        if cached_value:
            value = json.loads(cached_value)
            # Update local cache
            self.local_cache[key] = (value, time.time() + self.cache_ttl)
            return value
        
        return None
    
    async def set(self, key: str, value: Any, ttl: int = None):
        ttl = ttl or self.cache_ttl
        
        # Update both caches
        serialized_value = json.dumps(value, default=str)
        await self.redis.setex(key, ttl, serialized_value)
        self.local_cache[key] = (value, time.time() + ttl)
```

These patterns provide the architectural foundation for building a robust, scalable, and maintainable trading system that can handle high-frequency operations while maintaining data consistency and system reliability.

## MQL5 Integration Patterns

### 1. **MT5 ↔ API Communication Pattern**
Structured communication between MT5 Expert Advisor and Python backend:

```mql5
// MQL5 Side - TradingBot.mq5
class TradingBot {
private:
    RestClient*       m_api_client;
    TradingUtils*     m_trading_utils;
    datetime          m_last_heartbeat;
    bool              m_api_connected;
    
public:
    // Initialization with configuration
    int OnInit() {
        ApiConfig config;
        config.base_url = API_BASE_URL;
        config.api_key = API_KEY;
        config.timeout = API_TIMEOUT;
        config.max_retries = 3;
        
        m_api_client = new RestClient(config);
        m_trading_utils = new TradingUtils();
        
        return TestApiConnection() ? INIT_SUCCEEDED : INIT_FAILED;
    }
    
    // Heartbeat pattern for connection monitoring
    void SendHeartbeat() {
        string heartbeat_data = CreateHeartbeatJson();
        HttpResponse response = m_api_client.Post("/api/v1/heartbeat", heartbeat_data);
        
        if(response.success) {
            m_last_heartbeat = TimeCurrent();
            m_api_connected = true;
        } else {
            HandleConnectionError(response.error);
        }
    }
}
```

### 2. **Universal Order Execution Pattern**
Unified order handling for all MT5 order types:

```mql5
// MQL5 Side - Order Type Mapping
enum ENUM_API_ORDER_TYPE {
    API_ORDER_TYPE_BUY = 0,           // Market Buy
    API_ORDER_TYPE_SELL = 1,          // Market Sell
    API_ORDER_TYPE_BUY_LIMIT = 2,     // Buy Limit
    API_ORDER_TYPE_SELL_LIMIT = 3,    // Sell Limit
    API_ORDER_TYPE_BUY_STOP = 4,      // Buy Stop
    API_ORDER_TYPE_SELL_STOP = 5,     // Sell Stop
    API_ORDER_TYPE_BUY_STOP_LIMIT = 6, // Buy Stop Limit
    API_ORDER_TYPE_SELL_STOP_LIMIT = 7 // Sell Stop Limit
};

// Universal order execution method
ApiTradeResult ExecuteOrderByType(const ApiTradeRequest &request) {
    switch(request.order_type) {
        case API_ORDER_TYPE_BUY:
        case API_ORDER_TYPE_SELL:
            return ExecuteMarketOrder(request);
            
        case API_ORDER_TYPE_BUY_LIMIT:
        case API_ORDER_TYPE_SELL_LIMIT:
            return ExecuteLimitOrder(request);
            
        case API_ORDER_TYPE_BUY_STOP:
        case API_ORDER_TYPE_SELL_STOP:
            return ExecuteStopOrder(request);
            
        case API_ORDER_TYPE_BUY_STOP_LIMIT:
        case API_ORDER_TYPE_SELL_STOP_LIMIT:
            return ExecuteStopLimitOrder(request);
            
        default:
            return CreateErrorResult("Unsupported order type");
    }
}
```

### 3. **Risk Management Integration Pattern**
Real-time risk validation between MQL5 and Python:

```mql5
// MQL5 Side - Risk Validation
struct ApiRiskValidation {
    bool     is_valid;
    double   risk_score;
    string   risk_status;
    bool     position_size_valid;
    bool     daily_loss_valid;
    bool     drawdown_valid;
    bool     exposure_valid;
    bool     leverage_valid;
    string   errors;
    string   warnings;
    string   recommendations;
};

ApiRiskValidation ValidateTradeRisk(const ApiTradeRequest &request) {
    ApiRiskValidation validation;
    validation.is_valid = true;
    validation.risk_score = 0.0;
    
    // Position size validation
    if(!ValidatePositionSize(request)) {
        validation.position_size_valid = false;
        validation.is_valid = false;
        validation.risk_score += 20.0;
        validation.errors += "Position size exceeds maximum limit";
    }
    
    // Daily loss validation
    if(!ValidateDailyLossLimits(request)) {
        validation.daily_loss_valid = false;
        validation.is_valid = false;
        validation.risk_score += 25.0;
        validation.errors += "; Daily loss limit would be exceeded";
    }
    
    // Determine risk status
    if(validation.risk_score >= 75.0)
        validation.risk_status = "critical";
    else if(validation.risk_score >= 50.0)
        validation.risk_status = "warning";
    else if(validation.risk_score > 0.0)
        validation.risk_status = "caution";
    else
        validation.risk_status = "safe";
    
    return validation;
}
```

### 4. **Position Sizing Algorithm Pattern**
Multiple position sizing methods with risk-based calculations:

```mql5
// MQL5 Side - Position Sizing
ApiPositionSizeResponse CalculatePositionSize(const ApiPositionSizeRequest &request) {
    ApiPositionSizeResponse response;
    response.account_equity = request.account_equity > 0 ? 
        request.account_equity : AccountInfoDouble(ACCOUNT_EQUITY);
    
    // Calculate risk amount
    response.risk_amount = response.account_equity * (request.risk_percent / 100.0);
    
    // Calculate stop loss distance
    if(request.stop_loss_price > 0 && request.entry_price > 0) {
        response.stop_loss_distance = MathAbs(request.entry_price - request.stop_loss_price);
    } else if(request.stop_loss_pips > 0) {
        double pip_value = GetPipValue(request.symbol);
        response.stop_loss_distance = request.stop_loss_pips * pip_value;
    }
    
    // Apply sizing method
    if(request.sizing_method == "fixed_percent") {
        response.recommended_size = response.risk_amount / response.stop_loss_distance;
    } else if(request.sizing_method == "volatility_based") {
        double volatility = GetSymbolVolatility(request.symbol);
        double volatility_adjustment = 1.0 / (1.0 + volatility);
        double adjusted_risk = response.risk_amount * volatility_adjustment;
        response.recommended_size = adjusted_risk / response.stop_loss_distance;
    } else if(request.sizing_method == "atr_based") {
        double atr = GetSymbolATR(request.symbol);
        if(atr > 0) {
            response.stop_loss_distance = atr * 2.0; // 2x ATR as stop loss
        }
        response.recommended_size = response.risk_amount / response.stop_loss_distance;
    }
    
    // Normalize to lot size
    double lot_size = SymbolInfoDouble(request.symbol, SYMBOL_VOLUME_STEP);
    if(lot_size > 0) {
        response.recommended_size = NormalizeDouble(
            MathFloor(response.recommended_size / lot_size) * lot_size, 2
        );
    }
    
    return response;
}
```

### 5. **JSON Serialization Pattern**
Structured data exchange between MQL5 and Python API:

```mql5
// MQL5 Side - JSON Conversion
string TradeRequestToJson(const ApiTradeRequest &request) {
    string json = "{";
    json += "\"symbol\":\"" + request.symbol + "\",";
    json += "\"volume\":" + DoubleToString(request.volume, 2) + ",";
    json += "\"order_type\":" + IntegerToString(request.order_type) + ",";
    json += "\"price\":" + DoubleToString(request.price, 5) + ",";
    json += "\"stop_loss\":" + DoubleToString(request.stop_loss, 5) + ",";
    json += "\"take_profit\":" + DoubleToString(request.take_profit, 5) + ",";
    json += "\"comment\":\"" + request.comment + "\",";
    json += "\"magic_number\":" + IntegerToString(request.magic_number) + ",";
    json += "\"timestamp\":" + IntegerToString(TimeCurrent());
    json += "}";
    return json;
}

string AccountInfoToJson(const ApiAccountInfo &account) {
    string json = "{";
    json += "\"balance\":" + DoubleToString(account.balance, 2) + ",";
    json += "\"equity\":" + DoubleToString(account.equity, 2) + ",";
    json += "\"margin\":" + DoubleToString(account.margin, 2) + ",";
    json += "\"free_margin\":" + DoubleToString(account.free_margin, 2) + ",";
    json += "\"margin_level\":" + DoubleToString(account.margin_level, 2) + ",";
    json += "\"profit\":" + DoubleToString(account.profit, 2) + ",";
    json += "\"currency\":\"" + account.currency + "\",";
    json += "\"leverage\":" + IntegerToString(account.leverage) + ",";
    json += "\"company\":\"" + account.company + "\",";
    json += "\"server\":\"" + account.server + "\"";
    json += "}";
    return json;
}

// Simplified JSON parsing
string ExtractJsonString(string json, string key) {
    string search_pattern = "\"" + key + "\":\"";
    int start_pos = StringFind(json, search_pattern);
    if(start_pos < 0) return "";
    
    start_pos += StringLen(search_pattern);
    int end_pos = StringFind(json, "\"", start_pos);
    if(end_pos < 0) return "";
    
    return StringSubstr(json, start_pos, end_pos - start_pos);
}

double ExtractJsonDouble(string json, string key) {
    string search_pattern = "\"" + key + "\":";
    int start_pos = StringFind(json, search_pattern);
    if(start_pos < 0) return 0;
    
    start_pos += StringLen(search_pattern);
    int end_pos = StringFind(json, ",", start_pos);
    if(end_pos < 0) end_pos = StringFind(json, "}", start_pos);
    if(end_pos < 0) return 0;
    
    string value_str = StringSubstr(json, start_pos, end_pos - start_pos);
    StringReplace(value_str, " ", "");
    
    return StringToDouble(value_str);
}
```

### 6. **Error Handling and Recovery Pattern**
Comprehensive error handling with automatic recovery:

```mql5
// MQL5 Side - Error Handling
string ErrorDescription(int error_code) {
    switch(error_code) {
        case 0:     return "Success";
        case 4756:  return "Invalid request";
        case 4757:  return "Request failed";
        case 4769:  return "Insufficient funds";
        case 4770:  return "Invalid stops";
        case 4771:  return "Invalid trade volume";
        case 4772:  return "Market is closed";
        case 4773:  return "Trade is disabled";
        case 4774:  return "Not enough money";
        case 4775:  return "Price changed";
        case 4776:  return "Off quotes";
        case 4777:  return "Broker is busy";
        case 4778:  return "Requote";
        case 4779:  return "Order is locked";
        case 4780:  return "Long positions only allowed";
        case 4781:  return "Too many requests";
        case 4782:  return "Request timeout";
        default:    return "Error " + IntegerToString(error_code);
    }
}

// Connection recovery pattern
bool TestApiConnection() {
    if(m_api_client == NULL) return false;
    
    bool connected = m_api_client.TestConnection();
    
    if(connected) {
        m_api_connected = true;
        m_error_count = 0;
        m_last_error = "";
        
        if(DEBUG_MODE)
            Print("API connection successful");
    } else {
        m_api_connected = false;
        m_error_count++;
        m_last_error = m_api_client.GetLastError();
        
        Print("API connection failed: ", m_last_error);
        
        // Attempt reconnection after delay
        if(m_error_count <= 3) {
            Sleep(1000 * m_error_count); // Exponential backoff
            return TestApiConnection();
        }
    }
    
    return connected;
}
```

### 7. **Real-time Synchronization Pattern**
Continuous synchronization between MT5 and Python backend:

```mql5
// MQL5 Side - Real-time Updates
void MonitorPositions() {
    static datetime last_position_update = 0;
    
    // Update positions every 10 seconds
    if(TimeCurrent() - last_position_update < 10)
        return;
    
    last_position_update = TimeCurrent();
    SendPositionUpdates();
}

void SendPositionUpdates() {
    if(m_api_client == NULL || !m_api_connected) return;
    
    string positions_json = "[";
    bool first = true;
    
    for(int i = 0; i < PositionsTotal(); i++) {
        ulong ticket = PositionGetTicket(i);
        if(ticket > 0) {
            ApiPositionInfo position;
            if(m_trading_utils.GetPositionInfo(ticket, position)) {
                if(!first) positions_json += ",";
                positions_json += m_trading_utils.PositionInfoToJson(position);
                first = false;
            }
        }
    }
    
    positions_json += "]";
    
    string full_data = "{";
    full_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
    full_data += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
    full_data += "\"positions\":" + positions_json;
    full_data += "}";
    
    HttpResponse response = m_api_client.Post("/api/v1/positions/sync", full_data);
    
    if(!response.success && DEBUG_MODE) {
        Print("Failed to sync positions: ", response.error);
    }
}

// Trade transaction monitoring
void OnTradeTransaction(const MqlTradeTransaction& trans,
                       const MqlTradeRequest& request,
                       const MqlTradeResult& result) {
    // Only send transactions for our magic number
    if(request.magic != MAGIC_NUMBER) return;
    
    string transaction_json = "{";
    transaction_json += "\"type\":" + IntegerToString(trans.type) + ",";
    transaction_json += "\"deal\":" + IntegerToString(trans.deal) + ",";
    transaction_json += "\"order\":" + IntegerToString(trans.order) + ",";
    transaction_json += "\"symbol\":\"" + trans.symbol + "\",";
    transaction_json += "\"volume\":" + DoubleToString(trans.volume, 2) + ",";
    transaction_json += "\"price\":" + DoubleToString(trans.price, 5) + ",";
    transaction_json += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
    transaction_json += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
    transaction_json += "\"retcode\":" + IntegerToString(result.retcode);
    transaction_json += "}";
    
    HttpResponse response = m_api_client.Post("/api/v1/transactions", transaction_json);
    
    if(!response.success && DEBUG_MODE) {
        Print("Failed to send transaction: ", response.error);
    }
}
```

### 8. **Emergency Control Pattern**
Safety mechanisms for emergency situations:

```mql5
// MQL5 Side - Emergency Controls
void EmergencyStop() {
    Print("EMERGENCY STOP activated by API command!");
    
    // Close all positions
    CloseAllPositions();
    
    // Cancel all pending orders
    for(int i = OrdersTotal() - 1; i >= 0; i--) {
        ulong ticket = OrderGetTicket(i);
        if(ticket > 0 && OrderSelect(ticket)) {
            if(OrderGetInteger(ORDER_MAGIC) == MAGIC_NUMBER) {
                if(m_trading_utils != NULL) {
                    ApiTradeResult result = m_trading_utils.CancelOrder(ticket);
                    if(result.success) {
                        Print("Order ", ticket, " cancelled successfully");
                    }
                }
            }
        }
    }
    
    // Disable further trading
    m_api_connected = false;
    
    Print("Emergency stop completed - EA disabled");
}

void CloseAllPositions() {
    Print("Closing all positions by API command...");
    
    for(int i = PositionsTotal() - 1; i >= 0; i--) {
        ulong ticket = PositionGetTicket(i);
        if(ticket > 0 && PositionSelectByTicket(ticket)) {
            if(PositionGetInteger(POSITION_MAGIC) == MAGIC_NUMBER) {
                if(m_trading_utils != NULL) {
                    ApiTradeResult result = m_trading_utils.ClosePosition(ticket);
                    if(result.success) {
                        Print("Position ", ticket, " closed successfully");
                    } else {
                        Print("Failed to close position ", ticket, ": ", result.error);
                    }
                }
            }
        }
    }
}
```

## Integration Architecture Patterns

### **MT5 ↔ Python API Flow**
```
┌─────────────────┐    HTTP/JSON     ┌──────────────────┐
│   TradingBot    │◄─────────────────►│   FastAPI        │
│   Expert Advisor│                   │   Backend        │
│                 │    WebSocket      │                  │
│   - RestClient  │◄─────────────────►│   - Trading API  │
│   - TradingUtils│                   │   - Risk API     │
│   - Risk Mgmt   │                   │   - Market Data  │
└─────────────────┘                   └──────────────────┘
        │                                       │
        │ Real-time Updates                     │ Database
        │ Position Sync                         │ Operations
        │ Heartbeat                             │
        ▼                                       ▼
┌─────────────────┐                   ┌──────────────────┐
│   MT5 Terminal  │                   │   PostgreSQL     │
│   - Positions   │                   │   - Trades       │
│   - Orders      │                   │   - Positions    │
│   - Account     │                   │   - Risk Data    │
└─────────────────┘                   └──────────────────┘
```

These MQL5 integration patterns ensure robust, scalable, and maintainable communication between the MT5 terminal and the Python trading system, providing enterprise-grade reliability and performance for high-frequency trading operations.
