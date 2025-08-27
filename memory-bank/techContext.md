# Technology Context - MT5 ↔ Python Trading System

## Technology Stack Overview

### Core Technologies
- **Python 3.11+**: Modern Python with latest performance improvements and type hints
- **FastAPI**: High-performance async web framework for API development
- **MQL5**: MetaTrader 5 Expert Advisor programming language
- **Docker**: Containerization for consistent deployment environments
- **PostgreSQL 15+**: Primary database with time-series optimizations
- **Redis 7+**: In-memory caching and pub/sub messaging
- **WebSocket**: Real-time bidirectional communication protocol

### Development Environment

#### **Python Environment**
```bash
# Python version and virtual environment
python --version  # 3.11+
python -m venv trading-env
source trading-env/bin/activate  # Linux/Mac
trading-env\Scripts\activate     # Windows

# Core dependencies
pip install fastapi[all]==0.104.1
pip install uvicorn[standard]==0.24.0
pip install sqlalchemy[asyncio]==2.0.23
pip install asyncpg==0.29.0
pip install redis[hiredis]==5.0.1
pip install pydantic==2.5.0
pip install python-jose[cryptography]==3.3.0
pip install passlib[bcrypt]==1.7.4
pip install python-multipart==0.0.6
pip install websockets==12.0
pip install prometheus-client==0.19.0
```

#### **Database Setup**
```sql
-- PostgreSQL configuration for trading system
-- postgresql.conf optimizations
shared_buffers = 256MB
effective_cache_size = 1GB
maintenance_work_mem = 64MB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200

-- Time-series specific settings
max_connections = 200
work_mem = 4MB
```

#### **Redis Configuration**
```conf
# redis.conf optimizations for trading
maxmemory 512mb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
appendonly yes
appendfsync everysec
tcp-keepalive 300
timeout 0
```

### Development Tools & Frameworks

#### **Python Development Stack**
```python
# requirements-dev.txt
pytest==7.4.3
pytest-asyncio==0.21.1
pytest-cov==4.1.0
black==23.11.0
isort==5.12.0
flake8==6.1.0
mypy==1.7.1
pre-commit==3.6.0
alembic==1.13.1
httpx==0.25.2  # For testing async HTTP clients
factory-boy==3.3.0  # Test data generation
```

#### **Code Quality Tools**
```toml
# pyproject.toml
[tool.black]
line-length = 88
target-version = ['py311']
include = '\.pyi?$'
extend-exclude = '''
/(
  # directories
  \.eggs
  | \.git
  | \.hg
  | \.mypy_cache
  | \.tox
  | \.venv
  | build
  | dist
)/
'''

[tool.isort]
profile = "black"
multi_line_output = 3
line_length = 88
known_first_party = ["app"]

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = true
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_ignores = true
warn_no_return = true
warn_unreachable = true
strict_equality = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = ["test_*.py", "*_test.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = "--cov=app --cov-report=html --cov-report=term-missing"
```

### Docker Environment

#### **Development Docker Compose**
```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.dev
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://trading:password@postgres:5432/trading_dev
      - REDIS_URL=redis://redis:6379/0
      - JWT_SECRET_KEY=dev-secret-key-change-in-production
      - LOG_LEVEL=DEBUG
    volumes:
      - ./app:/app/app
      - ./tests:/app/tests
    depends_on:
      - postgres
      - redis
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_DB=trading_dev
      - POSTGRES_USER=trading
      - POSTGRES_PASSWORD=password
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init-db.sql:/docker-entrypoint-initdb.d/init-db.sql

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes

  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana_data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources

volumes:
  postgres_data:
  redis_data:
  grafana_data:
```

#### **Production Dockerfile**
```dockerfile
# Dockerfile
FROM python:3.11-slim as builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder stage
COPY --from=builder /root/.local /root/.local

# Create non-root user
RUN useradd --create-home --shell /bin/bash trading
USER trading

# Copy application code
COPY --chown=trading:trading ./app ./app

# Make sure scripts in .local are usable
ENV PATH=/root/.local/bin:$PATH

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### MQL5 Development Environment

#### **MT5 Terminal Setup**
```mql5
// Include/Config.mqh - Configuration constants
#define API_BASE_URL "http://localhost:8000/api/v1"
#define API_TIMEOUT 5000  // 5 seconds
#define MAX_RETRIES 3
#define HEARTBEAT_INTERVAL 30  // seconds

// Connection settings
#define USE_HTTPS false  // Set to true in production
#define API_KEY "your-api-key-here"
#define ACCOUNT_ID "MT5-Account-123"

// Risk management constants
#define MAX_POSITION_SIZE 10.0
#define MAX_DAILY_LOSS 1000.0
#define MAX_DRAWDOWN_PERCENT 5.0
```

#### **HTTP Client Library**
```mql5
// Include/HttpClient.mqh
#include <Trade\Trade.mqh>
#include <JAson.mqh>

class HttpClient {
private:
    string base_url;
    string api_key;
    int timeout;
    
public:
    HttpClient(string url, string key, int timeout_ms = 5000);
    
    // HTTP methods
    string Get(string endpoint, string params = "");
    string Post(string endpoint, string data);
    string Put(string endpoint, string data);
    string Delete(string endpoint);
    
    // Helper methods
    bool IsConnected();
    void SetTimeout(int timeout_ms);
    string GetLastError();
};

// Implementation
HttpClient::HttpClient(string url, string key, int timeout_ms = 5000) {
    base_url = url;
    api_key = key;
    timeout = timeout_ms;
}

string HttpClient::Post(string endpoint, string data) {
    string url = base_url + endpoint;
    string headers = "Content-Type: application/json\r\n";
    headers += "Authorization: Bearer " + api_key + "\r\n";
    
    char post_data[];
    char result[];
    string result_headers;
    
    StringToCharArray(data, post_data, 0, StringLen(data));
    
    int res = WebRequest(
        "POST",
        url,
        headers,
        timeout,
        post_data,
        result,
        result_headers
    );
    
    if (res == -1) {
        Print("WebRequest error: ", GetLastError());
        return "";
    }
    
    return CharArrayToString(result);
}
```

### Database Schema & Migrations

#### **Core Database Models**
```python
# app/models/base.py
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime

Base = declarative_base()

class BaseModel(Base):
    __abstract__ = True
    
    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

# app/models/trading.py
from sqlalchemy import Column, String, Numeric, DateTime, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid

class Account(BaseModel):
    __tablename__ = "accounts"
    
    account_id = Column(String(50), unique=True, index=True, nullable=False)
    broker = Column(String(50), nullable=False)
    account_type = Column(String(20), nullable=False)  # demo, live
    balance = Column(Numeric(15, 2), nullable=False)
    equity = Column(Numeric(15, 2), nullable=False)
    margin = Column(Numeric(15, 2), nullable=False)
    free_margin = Column(Numeric(15, 2), nullable=False)
    margin_level = Column(Numeric(8, 2), nullable=False)
    is_active = Column(Boolean, default=True)
    
    trades = relationship("Trade", back_populates="account")

class Trade(BaseModel):
    __tablename__ = "trades"
    
    trade_id = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    order_type = Column(String(20), nullable=False)  # buy, sell
    volume = Column(Numeric(10, 2), nullable=False)
    open_price = Column(Numeric(10, 5), nullable=False)
    close_price = Column(Numeric(10, 5), nullable=True)
    stop_loss = Column(Numeric(10, 5), nullable=True)
    take_profit = Column(Numeric(10, 5), nullable=True)
    commission = Column(Numeric(10, 2), default=0)
    swap = Column(Numeric(10, 2), default=0)
    profit = Column(Numeric(10, 2), nullable=True)
    status = Column(String(20), default="open")  # open, closed, cancelled
    opened_at = Column(DateTime(timezone=True), nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    metadata = Column(JSONB, nullable=True)
    
    account = relationship("Account", back_populates="trades")
```

#### **Alembic Migration Setup**
```python
# alembic/env.py
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from app.models.base import Base
from app.core.config import settings

# Import all models to ensure they're registered
from app.models.trading import Account, Trade
from app.models.market_data import TickData, OHLCData
from app.models.risk import RiskLimit, RiskEvent

config = context.config
config.set_main_option("sqlalchemy.url", str(settings.DATABASE_URL))

target_metadata = Base.metadata

def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, 
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()
```

### Configuration Management

#### **Environment Configuration**
```python
# app/core/config.py
from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Application
    APP_NAME: str = "MT5 Trading System"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 30
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_POOL_SIZE: int = 10
    
    # Security
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:8080"]
    
    # Trading
    MAX_POSITION_SIZE: float = 10.0
    MAX_DAILY_LOSS: float = 1000.0
    RISK_CHECK_INTERVAL: int = 5  # seconds
    
    # MT5 Integration
    MT5_TIMEOUT: int = 5000  # milliseconds
    MT5_MAX_RETRIES: int = 3
    MT5_HEARTBEAT_INTERVAL: int = 30  # seconds
    
    # Monitoring
    PROMETHEUS_PORT: int = 8001
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
```

#### **Environment Files**
```bash
# .env.development
DEBUG=true
LOG_LEVEL=DEBUG
DATABASE_URL=postgresql+asyncpg://trading:password@localhost:5432/trading_dev
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=dev-secret-key-change-in-production
CORS_ORIGINS=["http://localhost:3000","http://localhost:8080"]

# .env.production
DEBUG=false
LOG_LEVEL=INFO
DATABASE_URL=postgresql+asyncpg://trading:secure_password@postgres:5432/trading_prod
REDIS_URL=redis://redis:6379/0
JWT_SECRET_KEY=super-secure-production-key-256-bits
CORS_ORIGINS=["https://trading.yourdomain.com"]
```

### Testing Infrastructure

#### **Test Configuration**
```python
# tests/conftest.py
import pytest
import asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.database import get_db
from app.models.base import Base

# Test database URL
TEST_DATABASE_URL = "postgresql+asyncpg://trading:password@localhost:5432/trading_test"

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=True)
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # Drop tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()

@pytest.fixture
async def test_session(test_engine):
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session

@pytest.fixture
async def client(test_session):
    def override_get_db():
        yield test_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()
```

### Monitoring & Observability

#### **Prometheus Metrics**
```python
# app/core/metrics.py
from prometheus_client import Counter, Histogram, Gauge, start_http_server
import time

# Trading metrics
trades_total = Counter('trades_total', 'Total number of trades', ['status', 'symbol'])
trade_execution_time = Histogram('trade_execution_seconds', 'Trade execution time')
active_positions = Gauge('active_positions_total', 'Number of active positions')
account_balance = Gauge('account_balance', 'Account balance', ['account_id'])

# API metrics
http_requests_total = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
http_request_duration = Histogram('http_request_duration_seconds', 'HTTP request duration')

# System metrics
database_connections = Gauge('database_connections_active', 'Active database connections')
redis_connections = Gauge('redis_connections_active', 'Active Redis connections')

def start_metrics_server(port: int = 8001):
    start_http_server(port)

# Middleware for request metrics
class MetricsMiddleware:
    async def __call__(self, request, call_next):
        start_time = time.time()
        
        response = await call_next(request)
        
        duration = time.time() - start_time
        http_request_duration.observe(duration)
        http_requests_total.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code
        ).inc()
        
        return response
```

This technology context provides the complete foundation for developing, testing, and deploying the MT5 ↔ Python trading system with modern best practices and enterprise-grade tooling.
