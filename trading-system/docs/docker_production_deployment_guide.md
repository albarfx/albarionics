# Docker Production Deployment Guide

## Overview

This guide provides comprehensive instructions for deploying the Trading System in production using Docker Compose instead of Kubernetes. This approach offers enterprise-grade capabilities while maintaining simplicity and ease of management.

## Architecture

The production deployment includes:

- **Load Balancer**: NGINX with 3 API replicas for high availability
- **API Services**: 3 FastAPI instances with resource limits and health checks
- **Web Dashboard**: React application served by NGINX
- **Database**: PostgreSQL with persistent storage and backup
- **Cache**: Redis with persistence and clustering support
- **Monitoring**: Prometheus, Grafana, AlertManager stack
- **Backup System**: Automated PostgreSQL and Redis backups
- **Security**: Rate limiting, security headers, network isolation

## Prerequisites

### System Requirements

- **OS**: Linux (Ubuntu 20.04+ recommended) or Windows with WSL2
- **RAM**: Minimum 8GB, Recommended 16GB+
- **CPU**: Minimum 4 cores, Recommended 8+ cores
- **Storage**: Minimum 100GB SSD
- **Network**: Stable internet connection for market data

### Software Requirements

1. **Docker Engine** (20.10+)
   ```bash
   # Ubuntu/Debian
   curl -fsSL https://get.docker.com -o get-docker.sh
   sudo sh get-docker.sh
   
   # Add user to docker group
   sudo usermod -aG docker $USER
   ```

2. **Docker Compose** (2.0+)
   ```bash
   # Install Docker Compose
   sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
   sudo chmod +x /usr/local/bin/docker-compose
   ```

3. **Git** (for deployment)
   ```bash
   sudo apt update && sudo apt install git -y
   ```

## Pre-Deployment Setup

### 1. Environment Configuration

Copy and customize the production environment file:

```bash
cp .env.prod.example .env.prod
```

**Critical Environment Variables to Configure:**

```bash
# Database Configuration
POSTGRES_PASSWORD=your_secure_postgres_password
POSTGRES_DB=trading_system
POSTGRES_USER=trading_user

# Redis Configuration
REDIS_PASSWORD=your_secure_redis_password

# JWT Security
JWT_SECRET_KEY=your_jwt_secret_key_min_32_chars
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# MT5 Trading Configuration
MT5_LOGIN=your_mt5_login
MT5_PASSWORD=your_mt5_password
MT5_SERVER=your_mt5_server
MT5_PATH=/path/to/mt5/terminal

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=4

# Monitoring
GRAFANA_ADMIN_PASSWORD=your_grafana_password
PROMETHEUS_RETENTION_TIME=15d

# Backup Configuration
BACKUP_RETENTION_DAYS=7
S3_BACKUP_BUCKET=your-backup-bucket (optional)
AWS_REGION=us-east-1 (if using S3)

# SSL/TLS (if using HTTPS)
SSL_CERT_PATH=/path/to/ssl/cert.pem
SSL_KEY_PATH=/path/to/ssl/private.key

# Performance Tuning
POSTGRES_MAX_CONNECTIONS=200
REDIS_MAXMEMORY=2gb
NGINX_WORKER_PROCESSES=auto
```

### 2. SSL/TLS Setup (Recommended for Production)

For HTTPS deployment, obtain SSL certificates:

```bash
# Using Let's Encrypt (recommended)
sudo apt install certbot
sudo certbot certonly --standalone -d yourdomain.com

# Update nginx configuration to use SSL
# Certificates will be in /etc/letsencrypt/live/yourdomain.com/
```

### 3. Firewall Configuration

Configure firewall rules:

```bash
# Ubuntu/Debian with ufw
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable

# Block direct access to internal ports
sudo ufw deny 5432/tcp   # PostgreSQL
sudo ufw deny 6379/tcp   # Redis
sudo ufw deny 9090/tcp   # Prometheus
```

## Deployment Process

### 1. Clone and Prepare

```bash
# Clone the repository
git clone <repository-url>
cd trading-system

# Make deployment script executable (Linux/WSL)
chmod +x scripts/deploy-production.sh

# Or on Windows, run with bash
# bash scripts/deploy-production.sh
```

### 2. Deploy Production Environment

```bash
# Full deployment (recommended for first deployment)
./scripts/deploy-production.sh deploy

# Or step by step:
./scripts/deploy-production.sh build    # Build images
./scripts/deploy-production.sh up       # Start services
./scripts/deploy-production.sh status   # Check status
```

### 3. Verify Deployment

The deployment script will automatically check service health. Manual verification:

```bash
# Check all services are running
docker-compose -f docker-compose.prod.yml ps

# Check service logs
docker-compose -f docker-compose.prod.yml logs -f

# Test endpoints
curl http://localhost/api/health
curl http://localhost/api/docs
curl http://localhost/
```

## Access URLs

After successful deployment:

- **Web Dashboard**: http://localhost (or https://yourdomain.com)
- **API Documentation**: http://localhost/api/docs
- **Grafana Monitoring**: http://localhost/grafana
  - Username: admin
  - Password: (from GRAFANA_ADMIN_PASSWORD)
- **Prometheus Metrics**: http://localhost/prometheus

## Monitoring and Maintenance

### 1. Service Monitoring

**Grafana Dashboards** (pre-configured):
- System Overview
- API Performance
- Database Metrics
- Trading Performance
- Error Rates and Alerts

**Key Metrics to Monitor**:
- API response times
- Database connection pool
- Memory and CPU usage
- Trading strategy performance
- Error rates and exceptions

### 2. Log Management

```bash
# View service logs
./scripts/deploy-production.sh logs [service_name]

# View specific service logs
docker-compose -f docker-compose.prod.yml logs -f trading-api-1

# Log rotation is handled automatically
# Logs are stored in: /var/lib/docker/containers/
```

### 3. Backup Management

**Automated Backups**:
- Daily PostgreSQL backups at 2:00 AM
- Daily Redis backups at 2:00 AM
- 7-day retention (configurable)
- Optional S3 upload for off-site storage

**Manual Backup**:
```bash
# Trigger manual backup
docker exec trading-system-backup /scripts/backup.sh

# Restore from backup
docker exec -it trading-system-postgres pg_restore -U trading_user -d trading_system /backups/postgres/postgres_YYYYMMDD_HHMMSS.sql.gz
```

### 4. Updates and Maintenance

```bash
# Update application code
git pull origin main
./scripts/deploy-production.sh build
./scripts/deploy-production.sh restart

# Update specific service
./scripts/deploy-production.sh restart trading-api-1

# Scale API services (if needed)
docker-compose -f docker-compose.prod.yml up -d --scale trading-api=5
```

## Security Considerations

### 1. Network Security

- Services communicate through isolated Docker networks
- External access only through NGINX load balancer
- Rate limiting configured (100 req/min per IP)
- Security headers enabled

### 2. Data Security

- Database passwords stored in environment variables
- JWT tokens with configurable expiration
- Redis password protection
- SSL/TLS encryption for external communication

### 3. Access Control

- Non-root users in containers
- Read-only file systems where possible
- Resource limits to prevent DoS
- Health checks for automatic recovery

## Troubleshooting

### Common Issues

1. **Services Not Starting**
   ```bash
   # Check logs
   ./scripts/deploy-production.sh logs
   
   # Check resource usage
   docker stats
   
   # Restart problematic service
   ./scripts/deploy-production.sh restart [service_name]
   ```

2. **Database Connection Issues**
   ```bash
   # Check PostgreSQL logs
   docker-compose -f docker-compose.prod.yml logs postgres
   
   # Test database connection
   docker exec -it trading-system-postgres psql -U trading_user -d trading_system
   ```

3. **High Memory Usage**
   ```bash
   # Check memory usage
   docker stats
   
   # Adjust resource limits in docker-compose.prod.yml
   # Restart services
   ./scripts/deploy-production.sh restart
   ```

4. **SSL Certificate Issues**
   ```bash
   # Renew Let's Encrypt certificates
   sudo certbot renew
   
   # Restart NGINX
   ./scripts/deploy-production.sh restart nginx
   ```

### Performance Tuning

1. **Database Optimization**
   - Adjust `POSTGRES_MAX_CONNECTIONS`
   - Configure shared_buffers and work_mem
   - Enable connection pooling

2. **Redis Optimization**
   - Set appropriate `REDIS_MAXMEMORY`
   - Configure eviction policies
   - Enable persistence if needed

3. **API Scaling**
   - Increase number of API replicas
   - Adjust worker processes per container
   - Configure load balancer settings

## Disaster Recovery

### 1. Backup Strategy

- **Daily automated backups** to local storage
- **Weekly backups** to S3 (if configured)
- **Database dumps** with point-in-time recovery
- **Configuration backups** (environment files, certificates)

### 2. Recovery Procedures

```bash
# Stop services
./scripts/deploy-production.sh down

# Restore database from backup
docker run --rm -v postgres_data:/var/lib/postgresql/data \
  -v backup_data:/backups postgres:15 \
  pg_restore -U trading_user -d trading_system /backups/postgres/latest.sql.gz

# Restart services
./scripts/deploy-production.sh up
```

### 3. High Availability Setup

For critical production environments:

1. **Database Replication**
   - Configure PostgreSQL streaming replication
   - Use read replicas for reporting queries

2. **Load Balancer Redundancy**
   - Deploy multiple NGINX instances
   - Use external load balancer (HAProxy, AWS ALB)

3. **Multi-Node Deployment**
   - Deploy across multiple servers
   - Use Docker Swarm or external orchestration

## Support and Maintenance

### Regular Maintenance Tasks

1. **Weekly**:
   - Review monitoring dashboards
   - Check backup integrity
   - Update security patches

2. **Monthly**:
   - Review and rotate logs
   - Update SSL certificates
   - Performance optimization review

3. **Quarterly**:
   - Security audit
   - Disaster recovery testing
   - Capacity planning review

### Getting Help

- Check service logs first
- Review monitoring dashboards
- Consult this documentation
- Check Docker and application logs
- Review system resource usage

This production deployment provides enterprise-grade reliability and performance while maintaining the simplicity of Docker Compose management.
