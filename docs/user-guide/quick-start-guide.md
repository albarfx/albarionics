# MT5 Trading System - Quick Start Guide

## Get Trading in 15 Minutes

This guide will get you up and running with the MT5 Trading System in just 15 minutes. For detailed information, refer to the [Complete User Manual](complete-user-manual.md).

---

## Prerequisites Checklist

Before starting, ensure you have:
- ✅ **MetaTrader 5** installed and configured with a demo/live account
- ✅ **Docker Desktop** installed and running
- ✅ **Git** installed for downloading the system
- ✅ **Stable internet connection** with low latency

---

## Step 1: Download & Setup (3 minutes)

### Clone the Repository
```bash
# Download the system
git clone https://github.com/albarfx/albarionics.git
cd albarionics/trading-system

# Copy environment configuration
cp .env.example .env
```

### Quick Configuration
Edit the `.env` file with basic settings:
```env
# Essential settings - keep defaults for quick start
DATABASE_URL=postgresql://trading:password@localhost:5432/trading_db
REDIS_URL=redis://localhost:6379
API_HOST=0.0.0.0
API_PORT=8000

# Trading settings
MAX_POSITIONS=5
MAX_RISK_PERCENT=1.0
DEFAULT_MAGIC_NUMBER=12345
```

---

## Step 2: Start the System (2 minutes)

### Launch All Services
```bash
# Start the complete system
docker-compose -f docker-compose.dev.yml up -d

# Verify all services are running
docker-compose ps
```

**Expected Output:**
```
NAME                    STATUS
trading-system-api-1    Up (healthy)
trading-system-db-1     Up (healthy)  
trading-system-redis-1  Up (healthy)
```

### Verify System Health
```bash
# Test API connectivity
curl http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-09-06T03:00:00Z",
  "version": "1.0.0"
}
```

---

## Step 3: Install MT5 Expert Advisor (3 minutes)

### Copy Files to MT5
1. **Open MT5 Data Folder**: In MT5, go to `File > Open Data Folder`
2. **Copy Expert Advisor**:
   ```
   Copy: trading-system/mt5/Experts/TradingBot.mq5
   To: [MT5 Data Folder]/MQL5/Experts/
   ```
3. **Copy Include Files**:
   ```
   Copy: trading-system/mt5/Include/*.mqh
   To: [MT5 Data Folder]/MQL5/Include/
   ```

### Compile Expert Advisor
1. Open **MetaEditor** (F4 in MT5)
2. Open `TradingBot.mq5`
3. Click **Compile** (F7)
4. Verify **0 errors, 0 warnings**

### Attach to Chart
1. In MT5, open any chart (e.g., EURUSD M1)
2. Drag `TradingBot` from Navigator to the chart
3. **Configure Settings**:
   - API_BASE_URL: `http://127.0.0.1:8000`
   - MAGIC_NUMBER: `12345`
   - MAX_RISK_PERCENT: `1.0`
   - DEBUG_MODE: `true`
4. Click **OK**

---

## Step 4: Verify Connection (2 minutes)

### Check MT5 Connection
1. In MT5, check the **Experts** tab
2. Look for messages like:
   ```
   TradingBot EA initialized successfully
   API connection successful
   Heartbeat sent successfully
   ```

### Test API Connection
```bash
# Check if MT5 is communicating with API
curl http://localhost:8000/api/v1/health/basic
```

**Expected Response:**
```json
{
  "status": "healthy",
  "message": "API is operational",
  "timestamp": 1757098000.123
}
```

---

## Step 5: Execute Your First Trade (5 minutes)

### Method 1: Via API (Recommended for Testing)
```bash
# Create a small demo trade
curl -X POST "http://localhost:8000/api/v1/trading/trades" \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "MT5_DEMO_12345",
    "symbol": "EURUSD",
    "order_type": "buy",
    "volume": "0.01",
    "open_price": "1.0850",
    "stop_loss": "1.0800",
    "take_profit": "1.0900"
  }'
```

### Method 2: Via Web Dashboard
1. **Open Dashboard**: Navigate to `http://localhost:3000`
2. **Create Account**: Register with email/password
3. **Add MT5 Account**: Enter your MT5 account details
4. **Place Order**: Use the trading interface to create an order

### Verify Trade Execution
1. **Check MT5**: Look for the trade in MT5's Trade tab
2. **Check API Response**: Verify successful response from API call
3. **Monitor Position**: Watch real-time P&L updates

---

## Quick Verification Checklist

After completing all steps, verify:

### ✅ System Health
- [ ] All Docker containers running (`docker-compose ps`)
- [ ] API responding to health checks
- [ ] No error messages in logs

### ✅ MT5 Integration
- [ ] TradingBot.mq5 compiled without errors
- [ ] Expert Advisor attached to chart
- [ ] Connection messages in Experts tab
- [ ] Heartbeat messages appearing

### ✅ Trading Functionality
- [ ] Successfully created a test trade
- [ ] Trade appears in MT5 terminal
- [ ] Real-time position updates working
- [ ] P&L calculations accurate

---

## Next Steps

Now that your system is running:

### 1. Explore the Web Dashboard
- **Portfolio Overview**: Monitor your account performance
- **Risk Management**: Set up risk limits and alerts
- **Analytics**: View performance metrics and charts
- **Settings**: Configure advanced features

### 2. Configure Risk Management
```bash
# Set conservative risk limits for live trading
curl -X POST "http://localhost:8000/api/v1/risk/limits" \
  -H "Content-Type: application/json" \
  -d '{
    "max_daily_loss": 2.0,
    "max_positions": 3,
    "max_risk_per_trade": 1.0
  }'
```

### 3. Set Up Monitoring
- **Enable Notifications**: Configure email/SMS alerts
- **Monitor Performance**: Set up daily performance reports
- **Risk Alerts**: Configure risk threshold notifications

### 4. Advanced Features
- **Strategy Development**: Create custom trading strategies
- **Multi-Account**: Add additional MT5 accounts
- **API Integration**: Build custom applications using the API

---

## Common Quick Start Issues

### Issue: Docker containers not starting
**Solution:**
```bash
# Check Docker is running
docker --version

# Restart Docker Desktop
# Then retry: docker-compose -f docker-compose.dev.yml up -d
```

### Issue: MT5 Expert Advisor not connecting
**Solutions:**
1. **Check MT5 Settings**:
   - Tools > Options > Expert Advisors
   - Enable "Allow automated trading"
   - Enable "Allow DLL imports"
   - Enable "Allow WebRequest"

2. **Verify API URL**: Ensure API_BASE_URL is `http://127.0.0.1:8000`

3. **Check Firewall**: Ensure port 8000 is not blocked

### Issue: API returning errors
**Solution:**
```bash
# Check API logs
docker-compose logs api

# Restart API if needed
docker-compose restart api
```

### Issue: Trades not executing
**Solutions:**
1. **Check Account**: Ensure MT5 account has sufficient margin
2. **Verify Symbol**: Ensure trading symbol is available
3. **Check Market Hours**: Ensure market is open for the symbol
4. **Review Logs**: Check both API logs and MT5 Experts tab

---

## Support & Resources

### Immediate Help
- **Logs**: `docker-compose logs -f api` for API issues
- **MT5 Logs**: Check Experts tab in MT5 terminal
- **Health Check**: `curl http://localhost:8000/health`

### Documentation
- **Complete User Manual**: [complete-user-manual.md](complete-user-manual.md)
- **Troubleshooting**: [troubleshooting-faq.md](troubleshooting-faq.md)
- **API Documentation**: [../technical/api-documentation.md](../technical/api-documentation.md)

### Community
- **GitHub Issues**: Report bugs and get help
- **Discord**: Real-time community support
- **Email**: support@albarionics.com

---

## Success! 🎉

If you've completed all steps successfully, you now have:
- ✅ **Fully operational MT5 Trading System**
- ✅ **Real-time MT5 ↔ Python API communication**
- ✅ **Web dashboard for monitoring and control**
- ✅ **Your first successful trade execution**
- ✅ **Foundation for advanced trading strategies**

**Time to completion**: ~15 minutes  
**System status**: Production ready  
**Next step**: Explore advanced features in the Complete User Manual

---

*For detailed configuration, advanced features, and troubleshooting, see the [Complete User Manual](complete-user-manual.md).*

**Version**: 1.0.0  
**Last Updated**: September 6, 2025
