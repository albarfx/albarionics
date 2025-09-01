# MT5 Integration - MQL5 Expert Advisor & Libraries

This directory contains the MetaTrader 5 (MT5) integration components for the Albarionics Trading System. The MQL5 code provides a bridge between MT5 terminal and the Python FastAPI backend.

## 📁 Directory Structure

```
mt5/
├── Experts/
│   └── TradingBot.mq5          # Main Expert Advisor
├── Include/
│   ├── RestClient.mqh          # HTTP REST client library
│   └── TradingUtils.mqh        # Trading utility functions
├── Scripts/
│   └── ConnectionTest.mq5      # Connection testing script
└── README.md                   # This file
```

## 🚀 Quick Start

### 1. Installation

1. **Copy Files to MT5 Data Folder**:
   ```
   Copy all files to your MT5 data folder:
   - Experts/ → MQL5/Experts/
   - Include/ → MQL5/Include/
   - Scripts/ → MQL5/Scripts/
   ```

2. **Enable WebRequest URLs**:
   - Open MT5 → Tools → Options → Expert Advisors
   - Check "Allow WebRequest for listed URL"
   - Add: `http://localhost:8000`
   - Add: `https://your-api-domain.com` (if using remote API)

3. **Compile Code**:
   - Open MetaEditor (F4 in MT5)
   - Compile all .mq5 files
   - Fix any compilation errors

### 2. Testing Connection

1. **Run Connection Test**:
   - Ensure Python API is running (`docker-compose up`)
   - In MT5: Navigator → Scripts → ConnectionTest
   - Double-click to run with default parameters
   - Check Expert tab for test results

2. **Expected Output**:
   ```
   === MT5 ↔ Python API Connection Test Started ===
   ✅ PASSED: Basic connection successful
   ✅ PASSED: Health endpoint accessible
   ✅ PASSED: Account info retrieved from MT5
   ✅ PASSED: Account sync with API successful
   ✅ PASSED: Performance is excellent (< 100ms avg)
   === Connection Test Completed ===
   ```

### 3. Running the Expert Advisor

1. **Attach to Chart**:
   - Open any chart (e.g., EURUSD M1)
   - Navigator → Expert Advisors → TradingBot
   - Drag to chart or double-click

2. **Configure Parameters**:
   ```
   API_BASE_URL = "http://localhost:8000"
   API_KEY = ""                    # Optional API key
   MAGIC_NUMBER = 12345           # Unique identifier
   MAX_RISK_PERCENT = 2.0         # Risk per trade
   MAX_POSITIONS = 5              # Position limit
   DEBUG_MODE = true              # Enable logging
   ```

3. **Enable Auto Trading**:
   - Click "Auto Trading" button in MT5 toolbar
   - Ensure EA shows a smiley face (😊) on chart

## 📚 Component Documentation

### TradingBot.mq5 - Main Expert Advisor

**Purpose**: Primary EA that handles MT5 ↔ API communication

**Key Features**:
- ✅ Real-time API communication
- ✅ Automatic trade execution
- ✅ Position monitoring and sync
- ✅ Heartbeat mechanism
- ✅ Error recovery and reconnection
- ✅ Emergency stop functionality
- ✅ Comprehensive logging

**Input Parameters**:
```mql5
input string   API_BASE_URL = "http://localhost:8000";
input string   API_KEY = "";
input int      API_TIMEOUT = 5000;
input int      HEARTBEAT_INTERVAL = 30;
input int      MAGIC_NUMBER = 12345;
input bool     DEBUG_MODE = true;
input double   MAX_RISK_PERCENT = 2.0;
input int      MAX_POSITIONS = 5;
```

**Main Functions**:
- `OnInit()`: Initialize API connection and settings
- `OnTick()`: Process API requests and monitor positions
- `OnTimer()`: Send heartbeat and check for commands
- `OnTradeTransaction()`: Send trade events to API

### RestClient.mqh - HTTP Client Library

**Purpose**: Handles all HTTP communication with the Python API

**Key Features**:
- ✅ GET, POST, PUT, DELETE methods
- ✅ JSON request/response handling
- ✅ Authentication support (API key)
- ✅ Timeout and retry mechanisms
- ✅ Error handling and logging
- ✅ Connection testing

**Usage Example**:
```mql5
#include <RestClient.mqh>

// Initialize configuration
ApiConfig config;
config.base_url = "http://localhost:8000";
config.api_key = "your-api-key";
config.timeout = 5000;
config.debug_mode = true;

// Create client
RestClient* client = new RestClient(config);

// Make requests
HttpResponse response = client.Get("/api/v1/health");
if(response.success) {
    Print("API is healthy: ", response.body);
}

// Cleanup
delete client;
```

### TradingUtils.mqh - Trading Utilities

**Purpose**: Provides trading functions and utilities

**Key Features**:
- ✅ Market and pending order execution
- ✅ Position management (modify, close)
- ✅ Account information retrieval
- ✅ Risk calculation (position sizing)
- ✅ Price and volume normalization
- ✅ JSON conversion functions

**Usage Example**:
```mql5
#include <TradingUtils.mqh>

TradingUtils* utils = new TradingUtils();

// Get account information
ApiAccountInfo account = utils.GetAccountInfo();
Print("Balance: ", account.balance);

// Execute market order
ApiTradeRequest request;
request.symbol = "EURUSD";
request.volume = 0.01;
request.order_type = ORDER_TYPE_BUY;
request.stop_loss = 1.0950;
request.take_profit = 1.1050;

ApiTradeResult result = utils.ExecuteMarketOrder(request);
if(result.success) {
    Print("Trade executed: ", result.ticket);
}

delete utils;
```

### ConnectionTest.mq5 - Testing Script

**Purpose**: Comprehensive testing of MT5 ↔ API integration

**Test Coverage**:
1. **Basic Connection**: API reachability
2. **Health Endpoint**: Service status check
3. **Account Information**: Data sync testing
4. **Trading Endpoints**: Trade operations (demo mode)
5. **Error Handling**: Invalid requests
6. **Performance**: Latency and reliability

**Parameters**:
```mql5
input string   API_BASE_URL = "http://localhost:8000";
input string   API_KEY = "";
input int      API_TIMEOUT = 5000;
input bool     VERBOSE_OUTPUT = true;
input bool     TEST_TRADING_FUNCTIONS = false;  // Demo only!
```

## 🔧 Configuration

### MT5 Terminal Settings

1. **WebRequest Configuration**:
   ```
   Tools → Options → Expert Advisors
   ☑ Allow WebRequest for listed URL:
   - http://localhost:8000
   - https://your-production-api.com
   ```

2. **Expert Advisor Settings**:
   ```
   ☑ Allow automated trading
   ☑ Allow DLL imports
   ☑ Allow imports of external experts
   ```

### API Endpoints Used

The MQL5 code communicates with these API endpoints:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/health` | GET | Health check |
| `/api/v1/heartbeat` | POST | Keep-alive signal |
| `/api/v1/accounts/sync` | POST | Account data sync |
| `/api/v1/trades/pending` | GET | Get pending trades |
| `/api/v1/trades/result` | POST | Send trade results |
| `/api/v1/positions/sync` | POST | Position updates |
| `/api/v1/transactions` | POST | Trade transactions |
| `/api/v1/commands` | GET | API commands |
| `/api/v1/shutdown` | POST | Shutdown notification |

## 🚨 Error Handling

### Common Issues and Solutions

1. **"WebRequest not allowed"**:
   ```
   Solution: Add API URL to WebRequest whitelist
   Tools → Options → Expert Advisors → WebRequest URLs
   ```

2. **"Connection failed"**:
   ```
   Check:
   - Python API is running
   - Correct URL in API_BASE_URL
   - Firewall settings
   - Network connectivity
   ```

3. **"Trade execution failed"**:
   ```
   Check:
   - Auto trading is enabled
   - Account has sufficient margin
   - Symbol is available for trading
   - Market is open
   ```

4. **"JSON parsing error"**:
   ```
   Check:
   - API response format
   - Character encoding
   - Response size limits
   ```

### Error Codes

| Code | Description | Action |
|------|-------------|--------|
| -1 | WebRequest error | Check URL whitelist |
| 400 | Bad request | Validate JSON data |
| 401 | Unauthorized | Check API key |
| 404 | Not found | Verify endpoint URL |
| 500 | Server error | Check API logs |

## 📊 Performance Optimization

### Best Practices

1. **Minimize API Calls**:
   - Batch operations when possible
   - Use appropriate polling intervals
   - Cache frequently accessed data

2. **Optimize Network Usage**:
   - Use compression for large payloads
   - Implement request queuing
   - Handle rate limiting gracefully

3. **Memory Management**:
   - Delete objects properly
   - Avoid memory leaks in loops
   - Use appropriate data types

4. **Error Recovery**:
   - Implement exponential backoff
   - Queue failed requests for retry
   - Maintain connection state

### Performance Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| API Response Time | < 100ms | Average latency |
| Trade Execution | < 50ms | Order to confirmation |
| Heartbeat Interval | 30s | Keep-alive frequency |
| Reconnection Time | < 5s | After connection loss |
| Success Rate | > 99% | Request reliability |

## 🔒 Security Considerations

### Authentication

1. **API Key Management**:
   ```mql5
   // Store API key securely
   input string API_KEY = "";  // Set via EA parameters
   
   // Never hardcode in source
   // string api_key = "secret123";  // ❌ DON'T DO THIS
   ```

2. **HTTPS Usage**:
   ```mql5
   // Use HTTPS in production
   input string API_BASE_URL = "https://api.yourdomain.com";
   ```

### Data Protection

1. **Sensitive Data Handling**:
   - Don't log API keys or passwords
   - Mask sensitive information in debug output
   - Use secure communication channels

2. **Input Validation**:
   - Validate all API responses
   - Sanitize user inputs
   - Check data ranges and formats

## 🧪 Testing

### Unit Testing

Run individual component tests:

```mql5
// Test RestClient
RestClient* client = new RestClient(config);
bool connected = client.TestConnection();
Print("Connection test: ", connected ? "PASS" : "FAIL");

// Test TradingUtils
TradingUtils* utils = new TradingUtils();
ApiAccountInfo account = utils.GetAccountInfo();
Print("Account test: ", account.balance > 0 ? "PASS" : "FAIL");
```

### Integration Testing

Use the ConnectionTest script for comprehensive testing:

1. **Basic Tests** (always run):
   - Connection test
   - Health check
   - Account sync

2. **Advanced Tests** (demo account only):
   - Trade execution
   - Position management
   - Error scenarios

### Load Testing

Test performance under load:

```mql5
// Performance test example
int request_count = 100;
ulong start_time = GetMicrosecondCount();

for(int i = 0; i < request_count; i++) {
    HttpResponse response = client.Get("/api/v1/health");
    // Process response
}

ulong end_time = GetMicrosecondCount();
double avg_time = (end_time - start_time) / 1000.0 / request_count;
Print("Average response time: ", avg_time, " ms");
```

## 📈 Monitoring and Logging

### Log Levels

The system uses different log levels:

- **INFO**: Normal operations
- **WARNING**: Recoverable issues
- **ERROR**: Serious problems
- **DEBUG**: Detailed diagnostics

### Key Metrics to Monitor

1. **Connection Health**:
   - API response times
   - Connection success rate
   - Heartbeat status

2. **Trading Performance**:
   - Trade execution latency
   - Order success rate
   - Position sync accuracy

3. **System Resources**:
   - Memory usage
   - CPU utilization
   - Network bandwidth

### Log Analysis

Monitor these log patterns:

```
✅ Good:
"API connection successful"
"Heartbeat sent successfully"
"Trade executed successfully"

⚠️ Warning:
"API connection test failed - retrying"
"Position sync delayed"
"High latency detected"

❌ Error:
"Failed to create API client"
"Trade execution failed"
"Emergency stop activated"
```

## 🔄 Maintenance

### Regular Tasks

1. **Daily**:
   - Check EA status and logs
   - Verify API connectivity
   - Monitor trade execution

2. **Weekly**:
   - Review performance metrics
   - Update API endpoints if needed
   - Check for MT5 terminal updates

3. **Monthly**:
   - Code review and optimization
   - Security audit
   - Backup configuration

### Updates and Upgrades

1. **Code Updates**:
   - Test in demo environment first
   - Backup current version
   - Deploy during low-activity periods

2. **API Changes**:
   - Update endpoint URLs
   - Modify request/response formats
   - Test compatibility thoroughly

## 📞 Support and Troubleshooting

### Debug Mode

Enable detailed logging:

```mql5
input bool DEBUG_MODE = true;
```

This will output detailed information about:
- HTTP requests and responses
- Trade execution steps
- Error conditions
- Performance metrics

### Common Solutions

1. **Compilation Errors**:
   - Check MQL5 syntax
   - Verify include paths
   - Update to latest MT5 build

2. **Runtime Errors**:
   - Check Expert Advisors tab
   - Verify input parameters
   - Test with ConnectionTest script

3. **Performance Issues**:
   - Reduce polling frequency
   - Optimize API calls
   - Check network latency

### Getting Help

1. **Check Logs**: Always check MT5 Expert tab first
2. **Run Tests**: Use ConnectionTest script for diagnostics
3. **Documentation**: Review API documentation
4. **Community**: MT5 forums and MQL5 community

---

## 📄 License

Copyright 2025, Albarionics Trading System
Licensed under MIT License

## 🤝 Contributing

1. Follow MQL5 coding standards
2. Add comprehensive comments
3. Test thoroughly before submitting
4. Update documentation as needed

---

**⚠️ Risk Warning**: Trading involves substantial risk of loss. This software is for educational and research purposes. Always test on demo accounts before live trading.
