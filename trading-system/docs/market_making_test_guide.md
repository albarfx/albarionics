# Market Making Strategy Real Trading Test Guide

## Overview

This guide provides step-by-step instructions for running the conservative market making strategy test on your trading system. The test is designed to safely validate the market making strategy with real market conditions while maintaining strict risk controls.

## Prerequisites

### System Requirements
- ✅ **Trading System Deployed**: API, database, and MT5 integration working
- ✅ **MT5 Account**: Demo or live account with sufficient balance ($2,000+ recommended)
- ✅ **Market Data**: Real-time EURUSD and GBPUSD data feeds
- ✅ **System Health**: All integration tests passing (100% success rate achieved)

### Account Setup
- **Minimum Balance**: $2,000 USD
- **Recommended Balance**: $5,000 USD
- **Leverage**: Maximum 1:50 (conservative)
- **Account Type**: Demo recommended for first test

## Test Configuration

The test is configured with conservative parameters:

### Phase 1: Micro Testing (72 hours)
- **Quote Size**: 0.01 lots (micro lots)
- **Symbols**: EURUSD only
- **Max Daily Trades**: 50
- **Success Criteria**: 95% uptime, 70% fill rate, <1% drawdown

### Phase 2: Mini Lot Testing (168 hours)
- **Quote Size**: 0.1 lots
- **Symbols**: EURUSD, GBPUSD
- **Max Daily Trades**: 100
- **Success Criteria**: 95% uptime, 75% fill rate, <1.5% drawdown

### Phase 3: Full Conservative Testing (336 hours)
- **Quote Size**: 0.2 lots
- **Symbols**: EURUSD, GBPUSD
- **Max Daily Trades**: 200
- **Success Criteria**: 98% uptime, 80% fill rate, <2% drawdown

## Risk Management

### Built-in Safety Controls
- **Maximum Daily Loss**: 2% of account balance
- **Position Limits**: 0.5 lots total exposure
- **Emergency Stop**: Automatic shutdown on 3% drawdown
- **Adverse Selection Protection**: ML-based detection
- **Connection Monitoring**: Automatic reconnection

### Spread Configuration
- **Base Spread**: 2.0 basis points (very tight)
- **Maximum Spread**: 8.0 basis points (safety limit)
- **Dynamic Adjustment**: Based on volatility and ML predictions

## Quick Start Instructions

### Step 1: System Preparation

1. **Ensure System is Running**
   ```bash
   cd trading-system
   docker-compose -f docker-compose.dev.yml ps
   ```
   All services should be "Up" and healthy.

2. **Verify MT5 Connection**
   ```bash
   curl http://localhost:8000/api/v1/trading/connection/status
   ```
   Should return `{"connected": true}`

3. **Check Account Balance**
   ```bash
   curl http://localhost:8000/api/v1/accounts/balance
   ```
   Ensure balance meets minimum requirements.

### Step 2: Configure Test Parameters

1. **Review Configuration** (Optional)
   ```bash
   cat trading-system/configs/market_making_test_config.json
   ```

2. **Adjust Risk Limits** (If needed)
   Edit the configuration file to match your risk tolerance:
   - `max_daily_loss_amount`: Absolute dollar limit
   - `max_position_size`: Maximum position in lots
   - `quote_size`: Starting position size

### Step 3: Run the Test

1. **Start Market Making Test**
   ```bash
   cd trading-system
   python scripts/run_market_making_test.py
   ```

2. **Monitor Progress**
   The script will display real-time progress:
   ```
   ================================================================================
   STARTING MARKET MAKING REAL TRADING TEST
   ================================================================================
   Performing pre-flight checks...
   ✓ API Health check passed
   ✓ Database Connection check passed
   ✓ MT5 Connection check passed
   ✓ Account Balance check passed
   ✓ Market Hours check passed
   ✓ Risk Limits check passed
   ```

### Step 4: Monitor Real-time Performance

The test provides continuous monitoring with updates every 5 minutes:

```
Progress: Trades=15, P&L=$12.50, Drawdown=0.3%, Uptime=98.5%
```

### Step 5: Review Results

After completion, the test generates a comprehensive report:

```
================================================================================
MARKET MAKING TEST SUMMARY
================================================================================
Strategy: Conservative Market Making Test
Overall Success: ✓ PASSED
Phases Completed: 3/3

PERFORMANCE METRICS:
Total Trades: 245
Total P&L: $127.50
Max Drawdown: 1.2%
Average Uptime: 97.8%

RECOMMENDATIONS:
✓ Strategy showed positive P&L - consider increasing position sizes
✓ Low drawdown indicates good risk management
✓ Excellent system uptime - ready for production
```

## Monitoring and Alerts

### Real-time Dashboards
- **Grafana**: http://localhost/grafana
  - Trading System Overview dashboard
  - Market Making specific metrics
  - Real-time P&L and risk monitoring

### Key Metrics to Watch
1. **Inventory Levels**: Should stay within ±2.0 lots
2. **Spread Quality**: Spreads should be 2-8 basis points
3. **Fill Rates**: Target >70% quote fills
4. **Adverse Selection**: Should be <30%
5. **System Uptime**: Target >95%

### Alert Conditions
- **Inventory Warning**: 80% of maximum inventory
- **Spread Widening**: Spreads >5 basis points
- **Connection Issues**: MT5 disconnection
- **Risk Limits**: Approaching daily loss limits

## Emergency Procedures

### Manual Stop
If you need to stop the test manually:
```bash
# Press Ctrl+C in the terminal running the test
# Or send emergency stop via API:
curl -X POST http://localhost:8000/api/v1/strategies/{strategy_id}/emergency_stop
```

### Emergency Conditions (Automatic)
The system will automatically stop if:
- Drawdown exceeds 3%
- 10 consecutive losing trades
- Adverse selection rate >70%
- System uptime falls below critical levels

## Troubleshooting

### Common Issues

1. **"API Health check failed"**
   - Ensure trading system is running: `docker-compose up -d`
   - Check API logs: `docker-compose logs trading-api`

2. **"MT5 Connection check failed"**
   - Verify MT5 terminal is running and logged in
   - Check MT5 Expert Advisor is active
   - Ensure TradingBot.mq5 is compiled and running

3. **"Insufficient balance"**
   - Verify account balance meets minimum requirements
   - Check account currency matches configuration

4. **"Strategy deployment failed"**
   - Check API logs for detailed error messages
   - Verify database connectivity
   - Ensure all required parameters are provided

### Log Files
- **Test Execution**: `market_making_test.log`
- **API Logs**: `docker-compose logs trading-api`
- **Database Logs**: `docker-compose logs postgres`
- **MT5 Logs**: Check MT5 terminal Expert tab

## Performance Expectations

### Conservative Targets
- **Daily Return**: 0.1-0.3% of account value
- **Weekly Return**: 0.5-1.5% of account value
- **Maximum Drawdown**: <2% of account value
- **Sharpe Ratio**: >1.0 (risk-adjusted returns)

### Trade Characteristics
- **Average Trade Duration**: <30 minutes
- **Win Rate**: >60% (typical for market making)
- **Average Profit per Trade**: $0.50-$2.00 (depending on position size)
- **Daily Trade Count**: 50-200 trades

## Next Steps After Testing

### If Test Passes
1. **Scale Position Sizes**: Gradually increase quote sizes
2. **Add More Symbols**: Include additional major pairs
3. **Optimize Parameters**: Fine-tune spreads and inventory limits
4. **Deploy to Production**: Use production Docker environment

### If Test Fails
1. **Review Logs**: Analyze failure reasons in detail
2. **Adjust Parameters**: Reduce position sizes or widen spreads
3. **Check Market Conditions**: Ensure testing during normal market hours
4. **System Optimization**: Address any technical issues

## Support and Documentation

- **System Architecture**: `docs/trading_system_dev_phases.md`
- **API Documentation**: http://localhost:8000/docs
- **Integration Guide**: `docs/mt5_trading_cline_rules.md`
- **Production Deployment**: `docs/docker_production_deployment_guide.md`

## Safety Reminders

⚠️ **Important Safety Notes**:
- Start with demo account for first test
- Never risk more than you can afford to lose
- Monitor the test actively, especially during first 24 hours
- Keep MT5 terminal running and connected throughout test
- Ensure stable internet connection for duration of test

The market making test is designed to be conservative and safe, but real trading always involves risk. The comprehensive monitoring and emergency controls provide multiple layers of protection for your capital.
