# Trading System Monitoring & Observability Setup Guide

## Overview

This guide provides comprehensive instructions for setting up and using the monitoring and observability stack for the MT5 ↔ Python Trading System. The monitoring infrastructure includes Prometheus metrics collection, Grafana dashboards, Alertmanager for notifications, ELK stack for log analysis, and Loki for log aggregation.

## Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Trading API   │    │      MT5        │    │   PostgreSQL    │
│                 │    │                 │    │                 │
│   Metrics       │    │   Metrics       │    │   Metrics       │
│   Logs          │    │   Logs          │    │   Logs          │
└─────────┬───────┘    └─────────┬───────┘    └─────────┬───────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │      Prometheus         │
                    │   (Metrics Collection)  │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │     Alertmanager        │
                    │   (Alert Routing)       │
                    └─────────────────────────┘
                                 
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│    Filebeat     │    │    Promtail     │    │    Logstash     │
│  (Log Shipper)  │    │  (Log Shipper)  │    │ (Log Processing)│
└─────────┬───────┘    └─────────┬───────┘    └─────────┬───────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │        Loki             │
                    │   (Log Aggregation)     │
                    └─────────────────────────┘
                                 
                    ┌─────────────────────────┐
                    │      Grafana            │
                    │   (Visualization)       │
                    └─────────────────────────┘
                                 
                    ┌─────────────────────────┐
                    │    Elasticsearch        │
                    │   (Log Storage)         │
                    └─────────────────────────┘
                                 
                    ┌─────────────────────────┐
                    │       Kibana            │
                    │   (Log Analysis)        │
                    └─────────────────────────┘
```

## Components

### Core Monitoring Stack

1. **Prometheus** - Metrics collection and storage
2. **Grafana** - Visualization and dashboards
3. **Alertmanager** - Alert routing and notifications
4. **Node Exporter** - System metrics collection
5. **cAdvisor** - Container metrics collection

### Log Management Stack

1. **Loki** - Log aggregation and storage
2. **Promtail** - Log collection agent
3. **Elasticsearch** - Log storage and indexing
4. **Logstash** - Log processing pipeline
5. **Filebeat** - Log shipping agent
6. **Kibana** - Log analysis and visualization

### Additional Components

1. **Blackbox Exporter** - External endpoint monitoring
2. **PostgreSQL Exporter** - Database metrics
3. **Redis Exporter** - Cache metrics
4. **Jaeger** - Distributed tracing

## Quick Start

### 1. Start the Monitoring Stack

```bash
# Navigate to the trading system directory
cd trading-system

# Start the monitoring stack
docker-compose -f docker-compose.monitoring.yml up -d

# Verify all services are running
docker-compose -f docker-compose.monitoring.yml ps
```

### 2. Access the Dashboards

- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **Alertmanager**: http://localhost:9093
- **Kibana**: http://localhost:5601
- **Elasticsearch**: http://localhost:9200

### 3. Run Integration Tests

```bash
# Run monitoring integration tests
cd tests
python test_monitoring_integration.py
```

## Configuration Details

### Prometheus Configuration

The Prometheus configuration (`monitoring/prometheus/prometheus.yml`) includes:

- **Scrape Intervals**: 15 seconds for most targets
- **Retention**: 15 days of metrics data
- **Recording Rules**: Pre-calculated metrics for performance
- **Alert Rules**: Comprehensive alerting for system health

Key scrape jobs:
- `trading-api`: Trading system API metrics
- `node-exporter`: System metrics
- `cadvisor`: Container metrics
- `postgres-exporter`: Database metrics
- `redis-exporter`: Cache metrics
- `blackbox`: External endpoint monitoring

### Grafana Dashboards

Pre-configured dashboards include:

1. **Trading System Overview** (`trading-system-overview.json`)
   - System health metrics
   - API performance
   - Trading metrics
   - Account balances
   - Database connections

2. **Risk Management** (`risk-management.json`)
   - Risk limit monitoring
   - Position size tracking
   - VaR calculations
   - Drawdown analysis

### Alert Rules

Comprehensive alerting rules (`monitoring/prometheus/alerts.yml`):

#### System Health Alerts
- `APIDown`: Trading API is down
- `DatabaseDown`: PostgreSQL is unreachable
- `RedisDown`: Redis cache is down
- `HighMemoryUsage`: Memory usage > 85%
- `HighCPUUsage`: CPU usage > 80%

#### Performance Alerts
- `HighAPILatency`: API response time > 500ms
- `CriticalAPILatency`: API response time > 2s
- `HighErrorRate`: Error rate > 5%
- `LowCacheHitRate`: Cache hit rate < 80%

#### Trading-Specific Alerts
- `TradeExecutionLatency`: Trade execution > 100ms
- `FailedTradesHigh`: Failed trades > 1%
- `RiskLimitBreach`: Risk limits exceeded
- `PositionSizeViolation`: Position size limits violated
- `HighDrawdown`: Drawdown > 10%

#### Security Alerts
- `HighFailedLoginAttempts`: Failed logins > 10/min
- `RateLimitExceeded`: Rate limit breaches
- `SuspiciousActivity`: Unusual access patterns

### Alertmanager Configuration

Alert routing and notifications (`monitoring/alertmanager/alertmanager.yml`):

- **Email Notifications**: Critical alerts via email
- **Slack Integration**: Real-time notifications
- **PagerDuty**: Escalation for critical issues
- **Webhook**: Custom notification endpoints

### Log Processing

#### Logstash Pipeline

The Logstash configuration (`monitoring/logstash/pipeline/trading-system.conf`) processes:

- **Trading API logs**: JSON structured logs with request tracing
- **MT5 logs**: Expert Advisor execution logs
- **Database logs**: PostgreSQL query and performance logs
- **Security logs**: Authentication and authorization events
- **Risk logs**: Risk management events and alerts

#### Promtail Configuration

Promtail (`monitoring/promtail/promtail.yml`) collects logs from:

- Application log files
- Docker container logs
- System logs
- Security logs

## Monitoring Best Practices

### 1. Metrics Collection

- **Use consistent naming**: Follow Prometheus naming conventions
- **Add meaningful labels**: Include service, environment, instance
- **Monitor SLIs**: Focus on Service Level Indicators
- **Set appropriate scrape intervals**: Balance accuracy vs. storage

### 2. Alerting Strategy

- **Alert on symptoms, not causes**: Focus on user impact
- **Use severity levels**: Critical, Warning, Info
- **Avoid alert fatigue**: Tune thresholds carefully
- **Document runbooks**: Include resolution steps

### 3. Dashboard Design

- **Start with overview**: High-level system health
- **Drill-down capability**: From overview to details
- **Use consistent time ranges**: Align all panels
- **Include context**: Add annotations and descriptions

### 4. Log Management

- **Structure logs**: Use JSON format when possible
- **Include correlation IDs**: For request tracing
- **Set retention policies**: Balance storage vs. compliance
- **Use appropriate log levels**: DEBUG, INFO, WARN, ERROR

## Troubleshooting

### Common Issues

#### 1. Prometheus Not Scraping Targets

```bash
# Check Prometheus targets
curl http://localhost:9090/api/v1/targets

# Check service discovery
docker-compose -f docker-compose.monitoring.yml logs prometheus
```

#### 2. Grafana Dashboard Not Loading

```bash
# Check Grafana logs
docker-compose -f docker-compose.monitoring.yml logs grafana

# Verify datasource connectivity
curl -u admin:admin http://localhost:3000/api/datasources
```

#### 3. Alerts Not Firing

```bash
# Check alert rules
curl http://localhost:9090/api/v1/rules

# Check Alertmanager status
curl http://localhost:9093/api/v1/status
```

#### 4. Logs Not Appearing

```bash
# Check Loki status
curl http://localhost:3100/ready

# Check Promtail logs
docker-compose -f docker-compose.monitoring.yml logs promtail

# Check log file permissions
ls -la /var/log/trading-api/
```

### Performance Tuning

#### 1. Prometheus Storage

```yaml
# Adjust retention and storage settings
command:
  - '--storage.tsdb.retention.time=30d'
  - '--storage.tsdb.retention.size=10GB'
  - '--storage.tsdb.wal-compression'
```

#### 2. Grafana Performance

```yaml
# Optimize dashboard queries
# Use recording rules for complex queries
# Set appropriate refresh intervals
# Limit time ranges for heavy dashboards
```

#### 3. Log Processing

```yaml
# Tune Logstash pipeline
pipeline.workers: 4
pipeline.batch.size: 1000
pipeline.batch.delay: 50
```

## Security Considerations

### 1. Access Control

- **Enable authentication**: Grafana, Kibana
- **Use RBAC**: Role-based access control
- **Network segmentation**: Isolate monitoring network
- **TLS encryption**: Enable HTTPS for web interfaces

### 2. Data Protection

- **Sensitive data masking**: Remove PII from logs
- **Retention policies**: Comply with data regulations
- **Backup strategies**: Regular configuration backups
- **Audit logging**: Monitor access to monitoring systems

## Maintenance

### 1. Regular Tasks

- **Update dashboards**: Keep visualizations current
- **Review alert thresholds**: Adjust based on system changes
- **Clean up old data**: Manage storage usage
- **Test backup/restore**: Verify disaster recovery

### 2. Capacity Planning

- **Monitor storage growth**: Metrics and logs
- **Scale components**: Add resources as needed
- **Optimize queries**: Improve dashboard performance
- **Archive old data**: Long-term storage strategies

## Integration with Trading System

### 1. Custom Metrics

Add trading-specific metrics to your application:

```python
from prometheus_client import Counter, Histogram, Gauge

# Trading metrics
trades_total = Counter('trading_trades_total', 'Total trades executed', ['symbol', 'side'])
trade_duration = Histogram('trading_trade_duration_seconds', 'Trade execution time')
account_balance = Gauge('trading_account_balance', 'Account balance', ['account_id'])
```

### 2. Structured Logging

Use structured logging for better log processing:

```python
import structlog

logger = structlog.get_logger()

logger.info("Trade executed", 
           symbol="EURUSD", 
           volume=0.1, 
           price=1.1234,
           trade_id="12345")
```

### 3. Health Checks

Implement comprehensive health checks:

```python
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "dependencies": {
            "database": await check_database(),
            "redis": await check_redis(),
            "mt5": await check_mt5_connection()
        }
    }
```

## Support and Resources

### Documentation Links

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Alertmanager Documentation](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Loki Documentation](https://grafana.com/docs/loki/)
- [Elasticsearch Documentation](https://www.elastic.co/guide/)

### Community Resources

- [Prometheus Community](https://prometheus.io/community/)
- [Grafana Community](https://community.grafana.com/)
- [Elastic Community](https://discuss.elastic.co/)

For trading system specific monitoring questions, refer to the project documentation or create an issue in the project repository.
