# MT5 ↔ Python Trading System

A high-frequency automated trading system that bridges MetaTrader 5 (MT5) with a Python FastAPI backend through Docker containerization, featuring real-time risk management, multi-broker support, and advanced analytics.

## 🚀 Features

- **Seamless MT5 Integration**: Direct communication between MT5 Expert Advisors and Python backend
- **High-Performance Trading**: Sub-50ms order execution with low-latency optimization
- **Enterprise Risk Management**: Real-time risk controls, position limits, and compliance monitoring
- **Scalable Architecture**: Microservices design supporting multiple brokers and strategies
- **Production-Ready**: Full monitoring, alerting, and disaster recovery capabilities

## 🏗️ Architecture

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

### Core Components

- **FastAPI Backend**: High-performance async API with automatic documentation
- **PostgreSQL**: Time-series optimized database for trade and market data
- **Redis**: In-memory caching and pub/sub messaging
- **Docker**: Multi-container orchestration with health monitoring
- **Prometheus/Grafana**: Metrics collection and visualization
- **MT5 Expert Advisor**: Custom EA for seamless integration

## 🛠️ Technology Stack

- **Python 3.11+**: Modern Python with latest performance improvements
- **FastAPI**: High-performance async web framework
- **SQLAlchemy**: Async ORM with PostgreSQL support
- **Redis**: Caching and real-time messaging
- **Docker & Docker Compose**: Containerization and orchestration
- **Prometheus**: Metrics and monitoring
- **MQL5**: MetaTrader 5 Expert Advisor development

## 📋 Prerequisites

- **Docker & Docker Compose**: For containerized deployment
- **Python 3.11+**: For local development
- **MetaTrader 5**: Trading terminal
- **Git**: Version control

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd trading-system
```

### 2. Environment Setup

```bash
# Copy environment template
cp .env.example .env

# Edit .env file with your configuration
# At minimum, set a secure JWT_SECRET_KEY
```

### 3. Start the Development Environment

```bash
# Start all services
docker-compose -f docker-compose.dev.yml up -d

# Check service status
docker-compose -f docker-compose.dev.yml ps
```

### 4. Verify Installation

```bash
# Check API health
curl http://localhost:8000/health

# Access API documentation
open http://localhost:8000/docs

# Check Prometheus metrics
open http://localhost:9090

# Access Grafana dashboard
open http://localhost:3000
```

## 📁 Project Structure

```
trading-system/
├── api/                          # FastAPI application
│   ├── app/
│   │   ├── main.py              # Application entry point
│   │   ├── core/                # Core configuration and utilities
│   │   │   ├── config.py        # Settings and configuration
│   │   │   ├── database.py      # Database connection management
│   │   │   ├── redis.py         # Redis connection and caching
│   │   │   ├── metrics.py       # Prometheus metrics
│   │   │   └── exceptions.py    # Custom exception handling
│   │   ├── api/v1/              # API version 1
│   │   │   ├── api.py           # Main API router
│   │   │   └── endpoints/       # API endpoints
│   │   └── models/              # SQLAlchemy models
│   │       ├── trading.py       # Trading-related models
│   │       ├── market_data.py   # Market data models
│   │       └── risk.py          # Risk management models
│   ├── requirements.txt         # Python dependencies
│   ├── requirements-dev.txt     # Development dependencies
│   └── Dockerfile.dev           # Development Docker image
├── mt5/                         # MT5 Expert Advisor files
│   ├── Experts/                 # Expert Advisors
│   ├── Include/                 # Include files and libraries
│   └── Scripts/                 # Utility scripts
├── config/                      # Configuration files
│   └── redis.conf              # Redis configuration
├── scripts/                     # Database and utility scripts
│   └── init-db.sql             # Database initialization
├── monitoring/                  # Monitoring configuration
│   ├── prometheus.yml          # Prometheus configuration
│   └── grafana/                # Grafana dashboards
├── docker-compose.dev.yml      # Development environment
├── .env.example                # Environment template
└── README.md                   # This file
```

## 🔧 Development

### Local Development Setup

```bash
# Create Python virtual environment
python -m venv trading-env
source trading-env/bin/activate  # Linux/Mac
# or
trading-env\Scripts\activate     # Windows

# Install dependencies
cd api
pip install -r requirements.txt -r requirements-dev.txt

# Run the application locally
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Database Management

```bash
# Initialize database (first time)
docker-compose -f docker-compose.dev.yml exec api alembic upgrade head

# Create new migration
docker-compose -f docker-compose.dev.yml exec api alembic revision --autogenerate -m "Description"

# Apply migrations
docker-compose -f docker-compose.dev.yml exec api alembic upgrade head
```

### Code Quality

```bash
# Format code
black app/
isort app/

# Lint code
flake8 app/
mypy app/

# Run tests
pytest tests/ --cov=app
```

## 📊 API Documentation

Once the application is running, you can access:

- **Interactive API Docs**: http://localhost:8000/docs
- **ReDoc Documentation**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/api/v1/openapi.json

### Key Endpoints

- `GET /health` - Basic health check
- `GET /health/detailed` - Detailed system health
- `GET /api/v1/trading/` - Trading API information
- `GET /api/v1/accounts/` - Account management
- `GET /metrics` - Prometheus metrics (port 8001)

## 🔒 Security

### Environment Variables

Never commit sensitive information. Use environment variables for:

- Database credentials
- JWT secret keys
- API keys
- Broker credentials

### Authentication

The system uses JWT-based authentication:

```bash
# Example: Get access token
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username": "user", "password": "password"}'
```

## 📈 Monitoring

### Prometheus Metrics

Available at http://localhost:9090

Key metrics:
- `trades_total` - Total number of trades
- `trade_execution_seconds` - Trade execution time
- `http_requests_total` - HTTP request count
- `database_connections_active` - Active DB connections

### Grafana Dashboards

Available at http://localhost:3000 (admin/admin)

Pre-configured dashboards for:
- Trading performance
- System metrics
- API performance
- Risk management

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_trading.py

# Run integration tests
pytest tests/integration/
```

## 🚀 Deployment

### Production Environment

```bash
# Build production images
docker-compose -f docker-compose.prod.yml build

# Deploy to production
docker-compose -f docker-compose.prod.yml up -d

# Scale services
docker-compose -f docker-compose.prod.yml up -d --scale api=3
```

### Environment-Specific Configuration

- **Development**: `docker-compose.dev.yml`
- **Staging**: `docker-compose.staging.yml`
- **Production**: `docker-compose.prod.yml`

## 📝 Development Phases

The project follows a 6-phase development approach:

1. **Phase 1: Foundation & MVP** (Weeks 1-4) - ✅ **CURRENT**
2. **Phase 2: Core Trading Features** (Weeks 5-8)
3. **Phase 3: Advanced Trading & Analytics** (Weeks 9-12)
4. **Phase 4: Production Readiness** (Weeks 13-16)
5. **Phase 5: Advanced Features & Optimization** (Weeks 17-20)
6. **Phase 6: Testing & Launch** (Weeks 21-24)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Standards

- Follow PEP 8 for Python code
- Use type hints for all functions
- Write comprehensive tests
- Document all public APIs
- Follow conventional commit messages

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- **Documentation**: Check the `/docs` endpoint when running
- **Issues**: Create an issue in the repository
- **Discussions**: Use GitHub Discussions for questions

## 🔮 Roadmap

- [ ] **Phase 1**: Basic MT5 ↔ API communication ✅
- [ ] **Phase 2**: Advanced order management and risk controls
- [ ] **Phase 3**: Strategy framework and backtesting
- [ ] **Phase 4**: Production deployment and monitoring
- [ ] **Phase 5**: High-frequency optimization
- [ ] **Phase 6**: Full production launch

## ⚡ Performance Targets

- **Latency**: < 50ms from signal to MT5 order submission
- **Throughput**: Handle 1000+ trades per minute
- **Uptime**: 99.9% system availability
- **Response Time**: < 100ms for API endpoints

---

**Built with ❤️ for algorithmic traders**
