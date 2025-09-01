# MQL5 ↔ Python API Integration Testing Plan

## Overview

This document outlines the comprehensive testing strategy for validating the integration between the MT5 Expert Advisor (MQL5) and the Python FastAPI backend. The testing plan ensures seamless communication, data consistency, and performance requirements are met for production deployment.

## Testing Objectives

### Primary Goals
1. **Functional Integration**: Verify all MQL5 ↔ Python API communication works correctly
2. **Performance Validation**: Ensure sub-50ms execution latency targets are met
3. **Risk Management**: Validate cross-system risk controls and emergency procedures
4. **Data Consistency**: Ensure data synchronization between MT5 and database
5. **Error Handling**: Test recovery mechanisms and fault tolerance
6. **Scalability**: Validate system performance under load and concurrent connections

### Success Criteria
- ✅ All 8 order types execute successfully through complete flow
- ✅ Real-time position synchronization maintains <1 second latency
- ✅ Emergency controls respond within 100ms
- ✅ System handles 1000+ trades per minute without degradation
- ✅ 99.9% uptime during 24-hour stress test
- ✅ All risk limits enforced correctly across both systems

## Test Environment Setup

### Infrastructure Requirements
```yaml
# Test Environment Configuration
MT5_Terminals:
  - Demo Account 1: Primary testing terminal
  - Demo Account 2: Secondary terminal for multi-terminal testing
  - Demo Account 3: Load testing terminal

Python_Backend:
  - FastAPI: Latest version with all implemented endpoints
  - PostgreSQL: Test database with sample data
  - Redis: Cache and session management
  - Monitoring: Prometheus/Grafana for performance tracking

Network_Configuration:
  - Local network setup to minimize external latency
  - Dedicated test API endpoints
  - WebSocket connections for real-time testing
```

### Test Data Preparation
```sql
-- Sample test data setup
INSERT INTO accounts (id, broker, account_number, balance, equity) VALUES
('test-acc-1', 'Demo Broker', '12345', 10000.00, 10000.00),
('test-acc-2', 'Demo Broker', '12346', 50000.00, 50000.00);

INSERT INTO symbols (symbol, description, pip_value, min_volume, max_volume) VALUES
('EURUSD', 'Euro vs US Dollar', 0.0001, 0.01, 100.00),
('GBPUSD', 'British Pound vs US Dollar', 0.0001, 0.01, 100.00),
('USDJPY', 'US Dollar vs Japanese Yen', 0.01, 0.01, 100.00);
```

## Phase 1: End-to-End Integration Testing

### Test Suite 1.1: Order Execution Flow
**Objective**: Validate complete trade execution from MT5 to database

#### Test Case 1.1.1: Market Order Execution
```mql5
// Test: Market Buy Order
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 0.1;
request.order_type = API_ORDER_TYPE_BUY;
request.stop_loss = 0;
request.take_profit = 0;
request.comment = "Integration Test - Market Buy";
request.magic_number = 12345;

// Expected Results:
// - Order executed within 50ms
// - Database record created with correct details
// - Position synchronized in real-time
// - WebSocket notification sent
```

**Validation Steps**:
1. Execute market buy order through MQL5
2. Verify API receives request within 10ms
3. Confirm database trade record creation
4. Validate position appears in MT5 terminal
5. Check WebSocket real-time update delivery
6. Verify risk management calculations updated

#### Test Case 1.1.2: Limit Order Placement
```mql5
// Test: Buy Limit Order
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 0.1;
request.order_type = API_ORDER_TYPE_BUY_LIMIT;
request.price = 1.0800; // Below current market price
request.stop_loss = 1.0750;
request.take_profit = 1.0900;
request.comment = "Integration Test - Buy Limit";
request.magic_number = 12345;
request.expiration = TimeCurrent() + 3600; // 1 hour expiration

// Expected Results:
// - Pending order created successfully
// - Order stored in database with pending status
// - Order appears in MT5 pending orders
// - Expiration handling works correctly
```

#### Test Case 1.1.3: Stop Order Execution
```mql5
// Test: Sell Stop Order
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 0.1;
request.order_type = API_ORDER_TYPE_SELL_STOP;
request.price = 1.0750; // Below current market price
request.stop_loss = 1.0800;
request.take_profit = 1.0700;
request.comment = "Integration Test - Sell Stop";
request.magic_number = 12345;

// Expected Results:
// - Stop order placed correctly
// - Triggers when price reaches stop level
// - Converts to market order upon trigger
// - All transaction events logged
```

#### Test Case 1.1.4: Stop-Limit Order Management
```mql5
// Test: Buy Stop-Limit Order
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 0.1;
request.order_type = API_ORDER_TYPE_BUY_STOP_LIMIT;
request.price = 1.0900; // Stop price above current market
request.stop_loss = 1.0850;
request.take_profit = 1.0950;
request.comment = "Integration Test - Buy Stop-Limit";
request.magic_number = 12345;

// Expected Results:
// - Stop-limit order placed with correct parameters
// - Triggers at stop price, converts to limit order
// - Limit order execution at specified price or better
// - Complete order lifecycle tracked
```

### Test Suite 1.2: Position Management
**Objective**: Validate position modification and closing operations

#### Test Case 1.2.1: Position Modification
```python
# Test: Modify existing position stop loss and take profit
position_id = "test-position-1"
new_stop_loss = 1.0750
new_take_profit = 1.0950

# API Call
response = await trading_service.modify_position(
    position_id=position_id,
    stop_loss=new_stop_loss,
    take_profit=new_take_profit
)

# Expected Results:
# - Position modified successfully in MT5
# - Database updated with new SL/TP values
# - Real-time update sent via WebSocket
# - Risk calculations recalculated
```

#### Test Case 1.2.2: Partial Position Closing
```python
# Test: Close 50% of position
position_id = "test-position-1"
close_volume = 0.05  # Half of 0.1 lot position

response = await trading_service.close_position_partial(
    position_id=position_id,
    volume=close_volume
)

# Expected Results:
# - Partial close executed correctly
# - Remaining position updated
# - P&L calculated for closed portion
# - Position history maintained
```

### Test Suite 1.3: Real-time Synchronization
**Objective**: Validate real-time data synchronization between systems

#### Test Case 1.3.1: Position Synchronization
```mql5
// Test: Real-time position updates
void TestPositionSync() {
    // Open position in MT5
    ApiTradeRequest request;
    request.symbol = "EURUSD";
    request.volume = 0.1;
    request.order_type = API_ORDER_TYPE_BUY;
    
    ApiTradeResult result = ExecuteMarketOrder(request);
    
    // Verify synchronization timing
    datetime start_time = TimeCurrent();
    
    // Expected Results:
    // - Position appears in database within 1 second
    // - WebSocket update sent to connected clients
    // - Account balance updated in real-time
    // - Risk metrics recalculated automatically
}
```

#### Test Case 1.3.2: Account Information Sync
```mql5
// Test: Account information synchronization
void TestAccountSync() {
    // Trigger account info update
    SendAccountInfo();
    
    // Expected Results:
    // - Account balance synchronized
    // - Equity updates reflected
    // - Margin calculations accurate
    // - Free margin computed correctly
}
```

## Phase 2: API Endpoint Compatibility Testing

### Test Suite 2.1: Authentication & Authorization
**Objective**: Validate API security and access control

#### Test Case 2.1.1: API Key Authentication
```mql5
// Test: Valid API key authentication
ApiConfig config;
config.base_url = "http://127.0.0.1:8000";
config.api_key = "valid-test-api-key";
config.timeout = 5000;

RestClient client(config);
bool connected = client.TestConnection();

// Expected Results:
// - Authentication successful with valid key
// - Connection established
// - Subsequent API calls authorized
```

#### Test Case 2.1.2: Invalid Authentication Handling
```mql5
// Test: Invalid API key handling
ApiConfig config;
config.base_url = "http://127.0.0.1:8000";
config.api_key = "invalid-api-key";
config.timeout = 5000;

RestClient client(config);
bool connected = client.TestConnection();

// Expected Results:
// - Authentication fails gracefully
// - Appropriate error message returned
// - No system crash or hang
// - Retry mechanism works correctly
```

### Test Suite 2.2: JSON Payload Validation
**Objective**: Ensure JSON serialization/deserialization works correctly

#### Test Case 2.2.1: Trade Request JSON Format
```python
# Test: MQL5 to Python JSON conversion
expected_json = {
    "symbol": "EURUSD",
    "volume": 0.1,
    "order_type": 0,  # Market Buy
    "price": 0,
    "stop_loss": 1.0750,
    "take_profit": 1.0900,
    "comment": "Test Trade",
    "magic_number": 12345,
    "timestamp": 1640995200
}

# Validate JSON structure matches Python Pydantic schemas
trade_request = TradeRequest.parse_obj(expected_json)
assert trade_request.symbol == "EURUSD"
assert trade_request.volume == 0.1
```

#### Test Case 2.2.2: Response JSON Parsing
```mql5
// Test: Python to MQL5 JSON parsing
string response_json = "{\"success\":true,\"ticket\":123456,\"price\":1.0850,\"volume\":0.1,\"error\":\"\",\"retcode\":0}";

// Parse response
bool success = ExtractJsonString(response_json, "success") == "true";
ulong ticket = (ulong)ExtractJsonDouble(response_json, "ticket");
double price = ExtractJsonDouble(response_json, "price");

// Expected Results:
// - All fields parsed correctly
// - Data types converted properly
// - No parsing errors or exceptions
```

### Test Suite 2.3: Error Handling & Recovery
**Objective**: Test system resilience and error recovery

#### Test Case 2.3.1: Network Disconnection Recovery
```mql5
// Test: Automatic reconnection after network failure
void TestNetworkRecovery() {
    // Simulate network disconnection
    // (Disconnect network interface during test)
    
    // Attempt API call
    HttpResponse response = m_api_client.Post("/api/v1/heartbeat", "{}");
    
    // Reconnect network
    // (Reconnect network interface)
    
    // Expected Results:
    // - Connection failure detected
    // - Automatic retry mechanism activated
    // - Successful reconnection within 30 seconds
    // - Pending requests processed after reconnection
}
```

#### Test Case 2.3.2: API Server Restart Recovery
```python
# Test: Recovery from API server restart
async def test_server_restart_recovery():
    # Start with active connection
    assert await test_api_connection()
    
    # Simulate server restart
    # (Restart FastAPI server during test)
    
    # Wait for automatic reconnection
    await asyncio.sleep(60)
    
    # Expected Results:
    # - MT5 EA detects server unavailability
    # - Heartbeat mechanism triggers reconnection
    # - Connection restored automatically
    # - No data loss during downtime
```

## Phase 3: Risk Management Integration Testing

### Test Suite 3.1: Position Sizing Validation
**Objective**: Validate risk-based position sizing across systems

#### Test Case 3.1.1: Fixed Percent Risk Sizing
```python
# Test: 2% risk position sizing
sizing_request = {
    "account_id": "test-acc-1",
    "symbol": "EURUSD",
    "risk_percent": 2.0,
    "stop_loss_pips": 50,
    "entry_price": 1.0850,
    "sizing_method": "fixed_percent",
    "account_equity": 10000.0
}

response = await calculate_position_size(sizing_request)

# Expected Results:
# - Position size calculated correctly (0.04 lots for 2% risk)
# - Risk amount = $200 (2% of $10,000)
# - Stop loss distance properly calculated
# - Lot size normalized to broker requirements
```

#### Test Case 3.1.2: Volatility-Based Sizing
```python
# Test: Volatility-adjusted position sizing
sizing_request = {
    "account_id": "test-acc-1",
    "symbol": "EURUSD",
    "risk_percent": 2.0,
    "stop_loss_pips": 50,
    "entry_price": 1.0850,
    "sizing_method": "volatility_based",
    "account_equity": 10000.0
}

response = await calculate_position_size(sizing_request)

# Expected Results:
# - Position size adjusted for current volatility
# - Higher volatility = smaller position size
# - Volatility factor applied correctly
# - Risk amount maintained at target level
```

### Test Suite 3.2: Risk Limit Enforcement
**Objective**: Test risk limit validation and enforcement

#### Test Case 3.2.1: Maximum Position Size Limit
```mql5
// Test: Position size limit enforcement
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 10.0; // Exceeds maximum allowed
request.order_type = API_ORDER_TYPE_BUY;

ApiRiskValidation validation = ValidateTradeRisk(request);

// Expected Results:
// - Risk validation fails
// - Position size violation detected
// - Trade request rejected
// - Appropriate error message returned
```

#### Test Case 3.2.2: Daily Loss Limit Check
```python
# Test: Daily loss limit enforcement
async def test_daily_loss_limit():
    # Simulate daily loss approaching limit
    current_daily_pnl = -450  # $450 loss
    max_daily_loss = 500      # $500 limit
    
    # Attempt trade that would exceed limit
    trade_request = {
        "symbol": "EURUSD",
        "volume": 0.1,
        "order_type": 0,
        "potential_loss": 100  # Would total $550 loss
    }
    
    validation = await validate_trade_risk(trade_request)
    
    # Expected Results:
    # - Risk validation fails
    # - Daily loss limit violation detected
    # - Trade rejected with clear reason
    # - Risk manager notified
```

### Test Suite 3.3: Emergency Controls
**Objective**: Test emergency stop and risk control mechanisms

#### Test Case 3.3.1: Emergency Stop Activation
```python
# Test: Emergency stop functionality
async def test_emergency_stop():
    # Open multiple test positions
    positions = await create_test_positions(5)
    
    # Trigger emergency stop
    response = await emergency_stop_all_positions()
    
    # Expected Results:
    # - All positions closed within 100ms
    # - All pending orders cancelled
    # - Trading disabled immediately
    # - Emergency notification sent
    # - Audit log entry created
```

#### Test Case 3.3.2: Circuit Breaker Activation
```mql5
// Test: Automatic circuit breaker
void TestCircuitBreaker() {
    // Simulate rapid losses triggering circuit breaker
    // (Create scenario with multiple losing trades)
    
    // Expected Results:
    // - Circuit breaker activates at threshold
    // - New trades blocked automatically
    // - Existing positions maintained
    // - Risk manager alerted immediately
    // - Manual override required to resume
}
```

## Phase 4: Performance & Load Testing

### Test Suite 4.1: Latency Testing
**Objective**: Validate sub-50ms execution targets

#### Test Case 4.1.1: Order Execution Latency
```mql5
// Test: Measure end-to-end execution time
void TestExecutionLatency() {
    datetime start_time = GetMicrosecondCount();
    
    // Execute market order
    ApiTradeRequest request;
    request.symbol = "EURUSD";
    request.volume = 0.1;
    request.order_type = API_ORDER_TYPE_BUY;
    
    ApiTradeResult result = ExecuteMarketOrder(request);
    
    datetime end_time = GetMicrosecondCount();
    long execution_time = end_time - start_time;
    
    // Expected Results:
    // - Execution time < 50ms (50,000 microseconds)
    // - Consistent performance across multiple tests
    // - No significant latency spikes
}
```

#### Test Case 4.1.2: WebSocket Update Latency
```python
# Test: Real-time update delivery speed
async def test_websocket_latency():
    start_time = time.time()
    
    # Execute trade
    await execute_test_trade()
    
    # Wait for WebSocket update
    update_received = await wait_for_websocket_update()
    
    end_time = time.time()
    latency = (end_time - start_time) * 1000  # Convert to ms
    
    # Expected Results:
    # - WebSocket update received within 100ms
    # - Update contains correct trade information
    # - No message loss or duplication
```

### Test Suite 4.2: Throughput Testing
**Objective**: Validate system capacity under load

#### Test Case 4.2.1: High-Frequency Trading Simulation
```python
# Test: 1000 trades per minute capacity
async def test_high_frequency_throughput():
    trades_per_minute = 1000
    test_duration = 60  # seconds
    
    # Generate trade requests
    trade_requests = generate_test_trades(trades_per_minute)
    
    start_time = time.time()
    
    # Execute trades concurrently
    results = await asyncio.gather(*[
        execute_trade(request) for request in trade_requests
    ])
    
    end_time = time.time()
    
    # Expected Results:
    # - All 1000 trades executed successfully
    # - No performance degradation
    # - Database handles concurrent writes
    # - System remains responsive
```

#### Test Case 4.2.2: Concurrent MT5 Terminals
```mql5
// Test: Multiple MT5 terminals simultaneously
void TestMultiTerminalLoad() {
    // Configure 3 MT5 terminals with different magic numbers
    // Terminal 1: Magic 12345
    // Terminal 2: Magic 12346
    // Terminal 3: Magic 12347
    
    // Execute trades from all terminals simultaneously
    
    // Expected Results:
    // - All terminals operate independently
    // - No cross-terminal interference
    // - Database handles multiple connections
    // - Performance remains stable
}
```

### Test Suite 4.3: Stress Testing
**Objective**: Test system limits and failure modes

#### Test Case 4.3.1: 24-Hour Endurance Test
```python
# Test: Continuous operation for 24 hours
async def test_24_hour_endurance():
    test_duration = 24 * 60 * 60  # 24 hours in seconds
    start_time = time.time()
    
    while time.time() - start_time < test_duration:
        # Execute random trades
        await execute_random_trade()
        
        # Monitor system health
        health_status = await check_system_health()
        assert health_status.is_healthy
        
        # Wait before next trade
        await asyncio.sleep(random.uniform(1, 10))
    
    # Expected Results:
    # - System operates continuously without failure
    # - Memory usage remains stable
    # - No connection leaks or resource exhaustion
    # - All trades processed correctly
```

#### Test Case 4.3.2: Database Connection Exhaustion
```python
# Test: Database connection pool limits
async def test_connection_pool_limits():
    # Create more connections than pool size
    max_connections = 50  # Exceed pool size of 20
    
    connections = []
    for i in range(max_connections):
        try:
            conn = await create_database_connection()
            connections.append(conn)
        except Exception as e:
            # Expected: Connection pool exhaustion
            assert "connection pool" in str(e).lower()
            break
    
    # Expected Results:
    # - Pool limits enforced correctly
    # - Graceful handling of exhaustion
    # - No system crash or hang
    # - Connection recycling works
```

## Test Execution Schedule

### Week 1: Environment Setup & Basic Integration
- Day 1-2: Test environment configuration
- Day 3-4: Phase 1 - End-to-End Integration Testing
- Day 5: Phase 2 - API Endpoint Compatibility (Authentication)

### Week 2: Advanced Integration & Risk Testing
- Day 1-2: Phase 2 - JSON Validation & Error Handling
- Day 3-4: Phase 3 - Risk Management Integration
- Day 5: Phase 3 - Emergency Controls Testing

### Week 3: Performance & Load Testing
- Day 1-2: Phase 4 - Latency Testing
- Day 3-4: Phase 4 - Throughput Testing
- Day 5: Phase 4 - Stress Testing Setup

### Week 4: Extended Testing & Documentation
- Day 1-3: 24-hour endurance test execution
- Day 4: Results analysis and optimization
- Day 5: Test report generation and recommendations

## Success Metrics & KPIs

### Performance Metrics
- **Execution Latency**: < 50ms for 95% of trades
- **WebSocket Latency**: < 100ms for real-time updates
- **Throughput**: 1000+ trades per minute sustained
- **Uptime**: 99.9% during 24-hour test
- **Error Rate**: < 0.1% for all operations

### Functional Metrics
- **Order Execution**: 100% success rate for valid orders
- **Risk Validation**: 100% accuracy in risk limit enforcement
- **Data Synchronization**: < 1 second latency for position updates
- **Emergency Controls**: < 100ms response time
- **Recovery Time**: < 30 seconds for network reconnection

### Quality Metrics
- **Test Coverage**: 100% of critical integration paths
- **Defect Detection**: All critical and high-priority issues identified
- **Documentation**: Complete test results and recommendations
- **Automation**: 90% of tests automated for regression testing

## Risk Mitigation

### Identified Risks
1. **Network Latency**: External network conditions affecting performance
2. **MT5 API Limitations**: Broker-specific restrictions or rate limits
3. **Database Performance**: Query performance under high load
4. **Memory Leaks**: Long-running test causing resource exhaustion
5. **Data Corruption**: Concurrent access causing data inconsistency

### Mitigation Strategies
1. **Controlled Environment**: Use local network for consistent conditions
2. **Multiple Brokers**: Test with different demo accounts and brokers
3. **Database Optimization**: Monitor and optimize query performance
4. **Resource Monitoring**: Continuous monitoring of system resources
5. **Data Validation**: Comprehensive data integrity checks

## Test Deliverables

### Documentation
1. **Test Execution Report**: Detailed results for all test cases
2. **Performance Analysis**: Latency and throughput measurements
3. **Issue Log**: All defects found with severity and status
4. **Recommendations**: Optimization suggestions and next steps
5. **Automation Scripts**: Reusable test automation code

### Artifacts
1. **Test Data**: Sample data sets for regression testing
2. **Configuration Files**: Test environment setup configurations
3. **Monitoring Dashboards**: Grafana dashboards for test monitoring
4. **Performance Baselines**: Benchmark data for future comparisons
5. **Integration Checklist**: Go-live readiness checklist

## Conclusion

This comprehensive integration testing plan ensures the MQL5 ↔ Python API integration meets all functional, performance, and reliability requirements for production deployment. The systematic approach validates every aspect of the integration while providing clear metrics for success and detailed documentation for ongoing maintenance and optimization.

The testing plan supports the project's goal of achieving enterprise-grade reliability with sub-50ms execution latency while maintaining data consistency and robust risk management across the integrated trading system.
