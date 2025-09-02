# High Availability Deployment Guide - MT5 Trading System

## Overview

This guide covers the deployment and configuration of the MT5 Trading System in a high availability (HA) setup designed for production environments. The HA architecture provides fault tolerance, load balancing, and scalability to ensure 99.9% uptime for critical trading operations.

## Architecture Overview

### High Availability Components

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Load Balancer │    │   API Cluster   │    │   Database HA   │
│    (HAProxy)    │────│   (3 Replicas)  │────│  Primary/Replica│
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │              ┌─────────────────┐              │
         │              │  Redis Cluster  │              │
         └──────────────│   (3 Nodes)     │──────────────┘
                        └─────────────────┘
                                 │
                        ┌─────────────────┐
                        │   Monitoring    │
                        │ Prometheus/     │
                        │ Grafana/Loki    │
                        └─────────────────┘
```

### Key Features

- **Load Balancing**: HAProxy with round-robin distribution across 3 API instances
- **Database HA**: PostgreSQL primary-replica setup with automatic failover
- **Redis Clustering**: 3-node Redis cluster for session management and caching
- **Circuit Breaker**: Automatic failure detection and recovery
- **Health Monitoring**: Comprehensive health checks and monitoring
- **Performance Optimization**: Sub-50ms response times with enhanced connection pooling

## Prerequisites

### System Requirements

- **Operating System**: Linux (Ubuntu 20.04+ recommended) or Windows Server 2019+
- **Memory**: Minimum 16GB RAM (32GB recommended for production)
- **CPU**: Minimum 8 cores (16 cores recommended for production)
- **Storage**: SSD with minimum 100GB free space
- **Network**: Gigabit Ethernet with low latency

### Software Dependencies

- Docker 24.0+ and Docker Compose 2.0+
- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- HAProxy 2.8+

## Deployment Steps

### 1. Environment Preparation

```bash
# Clone the repository
git clone <repository-url>
cd trading-system

# Create necessary directories
mkdir -p config/{haproxy,postgresql,redis,nginx}
mkdir -p logs/{api,haproxy,postgresql,redis}
mkdir -p data/{postgresql,redis}

# Set proper permissions
chmod 755 config logs data
```

### 2. Configuration Setup

#### Environment Variables

Create `.env.ha` file:

```bash
# Database Configuration
DATABASE_URL=postgresql+asyncpg://trading_user:trading_pass@postgres-primary:5432/trading_db
DATABASE_POOL_SIZE=25
DATABASE_MAX_OVERFLOW=50
DATABASE_POOL_TIMEOUT=20
DATABASE_CONNECT_TIMEOUT=10
DATABASE_COMMAND_TIMEOUT=30

# High Availability Settings
HA_ENABLED=true
LOAD_BALANCER_ENABLED=true
CIRCUIT_BREAKER_ENABLED=true
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=60

# Redis Configuration
REDIS_URL=redis://redis-cluster:6379/0
REDIS_POOL_SIZE=20

# Security
JWT_SECRET_KEY=your-super-secret-jwt-key-here
API_KEY_SECRET=your-api-key-secret-here

# Monitoring
PROMETHEUS_PORT=9090
GRAFANA_PORT=3000
METRICS_ENABLED=true
```

#### SSL Certificate Setup (Production)

```bash
# Generate SSL certificates for HAProxy
openssl req -x509 -newkey rsa:4096 -keyout config/haproxy/ssl/trading-system.key \
  -out config/haproxy/ssl/trading-system.crt -days 365 -nodes \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=trading-system.local"

# Combine certificate and key for HAProxy
cat config/haproxy/ssl/trading-system.crt config/haproxy/ssl/trading-system.key > \
  config/haproxy/ssl/trading-system.pem
```

### 3. Database Setup

#### PostgreSQL Primary Configuration

Create `config/postgresql/postgresql.conf`:

```ini
# Connection Settings
listen_addresses = '*'
port = 5432
max_connections = 200

# Memory Settings
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB

# WAL Settings for Replication
wal_level = replica
max_wal_senders = 3
max_replication_slots = 3
wal_keep_size = 1GB

# Performance Settings
checkpoint_completion_target = 0.9
random_page_cost = 1.1
effective_io_concurrency = 200

# Logging
log_destination = 'stderr'
logging_collector = on
log_directory = '/var/log/postgresql'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_statement = 'mod'
log_min_duration_statement = 1000

# Trading-specific optimizations
synchronous_commit = on
fsync = on
full_page_writes = on
```

#### PostgreSQL Authentication

Create `config/postgresql/pg_hba.conf`:

```
# TYPE  DATABASE        USER            ADDRESS                 METHOD
local   all             all                                     trust
host    all             all             127.0.0.1/32            scram-sha-256
host    all             all             ::1/128                 scram-sha-256
host    all             all             172.20.0.0/16           scram-sha-256
host    replication     all             172.20.0.0/16           scram-sha-256
```

### 4. High Availability Deployment

#### Start the HA Stack

```bash
# Deploy high availability stack
docker-compose -f docker-compose.ha.yml up -d

# Verify all services are running
docker-compose -f docker-compose.ha.yml ps

# Check service health
docker-compose -f docker-compose.ha.yml exec haproxy wget -qO- http://localhost:8404/stats
```

#### Initialize Database

```bash
# Run database migrations
docker-compose -f docker-compose.ha.yml exec api-1 alembic upgrade head

# Verify database connectivity
docker-compose -f docker-compose.ha.yml exec api-1 python -c "
from app.core.database_ha import init_ha_database
import asyncio
asyncio.run(init_ha_database())
print('Database HA initialized successfully')
"
```

### 5. Load Balancer Configuration

#### HAProxy Statistics

Access HAProxy statistics at: `http://your-server:8404/stats`
- Username: `admin`
- Password: `admin123` (change in production)

#### Health Check Endpoints

- **Load Balancer Health**: `http://your-server:8405/health`
- **API Health**: `http://your-server/api/v1/health/basic`
- **Database Health**: `http://your-server/api/v1/health/detailed`

### 6. Monitoring Setup

#### Prometheus Configuration

The system includes comprehensive monitoring with:

- **Prometheus**: Metrics collection on port 9090
- **Grafana**: Dashboards on port 3000
- **Loki**: Log aggregation on port 3100
- **Alertmanager**: Alert routing and notifications

#### Access Monitoring

```bash
# Grafana Dashboard
http://your-server:3000
# Username: admin, Password: admin123

# Prometheus Metrics
http://your-server:9090

# View logs with Loki
http://your-server:3000/explore
```

## Performance Optimization

### Database Connection Pooling

The HA setup includes optimized connection pooling:

```python
# Enhanced connection pool settings
DATABASE_POOL_SIZE=25          # Base pool size
DATABASE_MAX_OVERFLOW=50       # Additional connections
DATABASE_POOL_TIMEOUT=20       # Connection timeout (seconds)
DATABASE_CONNECT_TIMEOUT=10    # Initial connection timeout
DATABASE_COMMAND_TIMEOUT=30    # Query execution timeout
```

### Circuit Breaker Configuration

```python
# Circuit breaker settings
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5    # Failures before opening
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=60    # Recovery attempt interval
```

### Load Balancer Optimization

HAProxy is configured for optimal trading performance:

- **Connection Limits**: 4096 concurrent connections
- **Timeouts**: Optimized for sub-50ms response times
- **Health Checks**: 10-second intervals with 3-failure threshold
- **Load Balancing**: Round-robin with sticky sessions for WebSocket

## Testing and Validation

### 1. Health Check Validation

```bash
# Test all health endpoints
curl -f http://your-server:8405/health
curl -f http://your-server/api/v1/health/basic
curl -f http://your-server/api/v1/health/detailed

# Expected response: HTTP 200 with health status
```

### 2. Load Balancing Test

```bash
# Test load distribution across API instances
for i in {1..9}; do
  curl -s http://your-server/api/v1/trading/ | jq -r '.timestamp'
  sleep 0.1
done

# Should distribute requests across api-1, api-2, api-3
```

### 3. Database Failover Test

```bash
# Simulate primary database failure
docker-compose -f docker-compose.ha.yml stop postgres-primary

# Test API continues working (degraded mode)
curl -f http://your-server/api/v1/health/detailed

# Restart primary database
docker-compose -f docker-compose.ha.yml start postgres-primary
```

### 4. Performance Validation

```bash
# Run performance tests
python tests/test_high_availability.py -v

# Expected results:
# - Response times < 50ms
# - 100% success rate for GET operations
# - Circuit breaker functionality working
# - Load balancing distributing requests evenly
```

## Troubleshooting

### Common Issues

#### 1. Database Connection Timeouts

**Symptoms**: POST requests timing out after 10 seconds

**Solution**:
```bash
# Check database connection pool status
curl http://your-server/api/v1/health/detailed

# Increase connection pool size if needed
# Edit .env.ha:
DATABASE_POOL_SIZE=35
DATABASE_MAX_OVERFLOW=70

# Restart services
docker-compose -f docker-compose.ha.yml restart
```

#### 2. Load Balancer Health Check Failures

**Symptoms**: HAProxy showing servers as DOWN

**Solution**:
```bash
# Check API instance health
docker-compose -f docker-compose.ha.yml logs api-1
docker-compose -f docker-compose.ha.yml logs api-2
docker-compose -f docker-compose.ha.yml logs api-3

# Restart unhealthy instances
docker-compose -f docker-compose.ha.yml restart api-1
```

#### 3. Redis Cluster Issues

**Symptoms**: Session management failures

**Solution**:
```bash
# Check Redis cluster status
docker-compose -f docker-compose.ha.yml exec redis-cluster redis-cli cluster nodes

# Restart Redis cluster if needed
docker-compose -f docker-compose.ha.yml restart redis-cluster redis-node-2 redis-node-3
```

### Monitoring and Alerts

#### Key Metrics to Monitor

1. **Response Time**: < 50ms for 95th percentile
2. **Error Rate**: < 0.1% for all endpoints
3. **Database Connection Pool**: < 80% utilization
4. **Memory Usage**: < 80% on all instances
5. **CPU Usage**: < 70% average load

#### Alert Thresholds

```yaml
# Prometheus alert rules
- alert: HighResponseTime
  expr: http_request_duration_seconds{quantile="0.95"} > 0.05
  for: 2m
  
- alert: DatabaseConnectionPoolHigh
  expr: database_connection_pool_utilization > 0.8
  for: 1m
  
- alert: APIInstanceDown
  expr: up{job="trading-api"} == 0
  for: 30s
```

## Security Considerations

### Production Security Checklist

- [ ] Change default passwords for all services
- [ ] Enable SSL/TLS for all external connections
- [ ] Configure firewall rules to restrict access
- [ ] Enable audit logging for all database operations
- [ ] Set up proper backup and disaster recovery procedures
- [ ] Configure rate limiting and DDoS protection
- [ ] Enable two-factor authentication for admin access
- [ ] Regular security updates and vulnerability scanning

### Network Security

```bash
# Configure firewall (Ubuntu/Debian)
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw allow 22/tcp    # SSH (restrict to specific IPs)
ufw deny 5432/tcp   # PostgreSQL (internal only)
ufw deny 6379/tcp   # Redis (internal only)
ufw enable
```

## Backup and Disaster Recovery

### Database Backup

```bash
# Automated backup script
#!/bin/bash
BACKUP_DIR="/backups/postgresql"
DATE=$(date +%Y%m%d_%H%M%S)

# Create backup
docker-compose -f docker-compose.ha.yml exec -T postgres-primary \
  pg_dump -U trading_user trading_db > "$BACKUP_DIR/backup_$DATE.sql"

# Compress backup
gzip "$BACKUP_DIR/backup_$DATE.sql"

# Keep only last 7 days of backups
find "$BACKUP_DIR" -name "backup_*.sql.gz" -mtime +7 -delete
```

### Configuration Backup

```bash
# Backup all configuration files
tar -czf config_backup_$(date +%Y%m%d).tar.gz \
  config/ \
  docker-compose.ha.yml \
  .env.ha \
  monitoring/
```

## Scaling and Capacity Planning

### Horizontal Scaling

To add more API instances:

1. Update `docker-compose.ha.yml` to add `api-4`, `api-5`, etc.
2. Update HAProxy configuration to include new instances
3. Restart load balancer: `docker-compose -f docker-compose.ha.yml restart haproxy`

### Database Scaling

For read-heavy workloads:

1. Add more read replicas to `docker-compose.ha.yml`
2. Update `DATABASE_READ_REPLICAS` environment variable
3. Restart API instances to pick up new replicas

### Performance Targets

- **Latency**: < 50ms for 95th percentile
- **Throughput**: > 1000 requests/second
- **Availability**: 99.9% uptime
- **Concurrent Users**: > 1000 simultaneous connections

## Maintenance Procedures

### Rolling Updates

```bash
# Update API instances one by one (zero downtime)
docker-compose -f docker-compose.ha.yml stop api-1
docker-compose -f docker-compose.ha.yml build api-1
docker-compose -f docker-compose.ha.yml start api-1

# Wait for health check to pass, then repeat for api-2, api-3
```

### Database Maintenance

```bash
# Scheduled maintenance window
# 1. Switch to replica for reads
# 2. Perform maintenance on primary
# 3. Switch back to primary

# Example: Database vacuum
docker-compose -f docker-compose.ha.yml exec postgres-primary \
  psql -U trading_user -d trading_db -c "VACUUM ANALYZE;"
```

## Support and Monitoring

### Log Locations

- **API Logs**: `docker-compose -f docker-compose.ha.yml logs api-1`
- **HAProxy Logs**: `docker-compose -f docker-compose.ha.yml logs haproxy`
- **Database Logs**: `docker-compose -f docker-compose.ha.yml logs postgres-primary`
- **Redis Logs**: `docker-compose -f docker-compose.ha.yml logs redis-cluster`

### Performance Monitoring

Access real-time metrics:
- **Grafana Dashboard**: http://your-server:3000
- **Prometheus Metrics**: http://your-server:9090
- **HAProxy Stats**: http://your-server:8404/stats

### Emergency Procedures

#### Complete System Failure

1. Check all service status: `docker-compose -f docker-compose.ha.yml ps`
2. Review logs for errors: `docker-compose -f docker-compose.ha.yml logs`
3. Restart failed services: `docker-compose -f docker-compose.ha.yml restart <service>`
4. If database corruption: Restore from latest backup
5. Notify stakeholders of system status

#### Database Emergency

1. Switch to read-only mode if primary fails
2. Promote replica to primary if needed
3. Restore from backup if data corruption detected
4. Update connection strings to point to new primary

This high availability setup ensures your MT5 Trading System can handle production workloads with enterprise-grade reliability, performance, and scalability.
