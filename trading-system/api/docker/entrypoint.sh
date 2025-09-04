#!/bin/bash

# Trading System API Production Entrypoint
# Handles initialization, health checks, and graceful startup

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    local level=$1
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    case $level in
        INFO)  echo -e "${GREEN}[INFO]${NC} ${timestamp} - $message" ;;
        WARN)  echo -e "${YELLOW}[WARN]${NC} ${timestamp} - $message" ;;
        ERROR) echo -e "${RED}[ERROR]${NC} ${timestamp} - $message" ;;
        DEBUG) echo -e "${BLUE}[DEBUG]${NC} ${timestamp} - $message" ;;
    esac
}

# Error handling
error_exit() {
    log ERROR "$1"
    exit 1
}

# Signal handlers for graceful shutdown
shutdown_handler() {
    log INFO "Received shutdown signal, initiating graceful shutdown..."
    
    # Send SIGTERM to all child processes
    if [[ -n "${API_PID:-}" ]]; then
        log INFO "Stopping API server (PID: $API_PID)..."
        kill -TERM "$API_PID" 2>/dev/null || true
        
        # Wait for graceful shutdown
        local timeout=30
        while kill -0 "$API_PID" 2>/dev/null && [[ $timeout -gt 0 ]]; do
            sleep 1
            ((timeout--))
        done
        
        # Force kill if still running
        if kill -0 "$API_PID" 2>/dev/null; then
            log WARN "Force killing API server..."
            kill -KILL "$API_PID" 2>/dev/null || true
        fi
    fi
    
    log INFO "Graceful shutdown completed"
    exit 0
}

# Set up signal handlers
trap shutdown_handler SIGTERM SIGINT SIGQUIT

# Environment validation
validate_environment() {
    log INFO "Validating environment configuration..."
    
    # Required environment variables
    local required_vars=(
        "DATABASE_HOST"
        "DATABASE_PORT"
        "DATABASE_NAME"
        "REDIS_HOST"
        "REDIS_PORT"
    )
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            error_exit "Required environment variable $var is not set"
        fi
    done
    
    # Validate numeric values
    if ! [[ "${DATABASE_PORT}" =~ ^[0-9]+$ ]]; then
        error_exit "DATABASE_PORT must be a number"
    fi
    
    if ! [[ "${REDIS_PORT}" =~ ^[0-9]+$ ]]; then
        error_exit "REDIS_PORT must be a number"
    fi
    
    log INFO "Environment validation completed successfully"
}

# Database connectivity check
check_database() {
    log INFO "Checking database connectivity..."
    
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if python -c "
import psycopg2
import os
import sys

try:
    conn = psycopg2.connect(
        host=os.environ['DATABASE_HOST'],
        port=os.environ['DATABASE_PORT'],
        database=os.environ['DATABASE_NAME'],
        user=os.environ.get('DATABASE_USER', 'trading_user'),
        password=os.environ.get('DATABASE_PASSWORD', ''),
        connect_timeout=5
    )
    conn.close()
    print('Database connection successful')
    sys.exit(0)
except Exception as e:
    print(f'Database connection failed: {e}')
    sys.exit(1)
" 2>/dev/null; then
            log INFO "Database connectivity check passed"
            return 0
        fi
        
        log WARN "Database connection attempt $attempt/$max_attempts failed, retrying in 2 seconds..."
        sleep 2
        ((attempt++))
    done
    
    error_exit "Database connectivity check failed after $max_attempts attempts"
}

# Redis connectivity check
check_redis() {
    log INFO "Checking Redis connectivity..."
    
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if python -c "
import redis
import os
import sys

try:
    r = redis.Redis(
        host=os.environ['REDIS_HOST'],
        port=int(os.environ['REDIS_PORT']),
        password=os.environ.get('REDIS_PASSWORD', ''),
        socket_connect_timeout=5,
        socket_timeout=5
    )
    r.ping()
    print('Redis connection successful')
    sys.exit(0)
except Exception as e:
    print(f'Redis connection failed: {e}')
    sys.exit(1)
" 2>/dev/null; then
            log INFO "Redis connectivity check passed"
            return 0
        fi
        
        log WARN "Redis connection attempt $attempt/$max_attempts failed, retrying in 2 seconds..."
        sleep 2
        ((attempt++))
    done
    
    error_exit "Redis connectivity check failed after $max_attempts attempts"
}

# Run database migrations
run_migrations() {
    log INFO "Running database migrations..."
    
    if command -v alembic &> /dev/null; then
        # Check if migrations are needed
        if alembic current &> /dev/null; then
            local current_revision=$(alembic current 2>/dev/null | grep -o '[a-f0-9]\{12\}' | head -1)
            local head_revision=$(alembic heads 2>/dev/null | grep -o '[a-f0-9]\{12\}' | head -1)
            
            if [[ "$current_revision" != "$head_revision" ]]; then
                log INFO "Applying database migrations..."
                alembic upgrade head
                log INFO "Database migrations completed successfully"
            else
                log INFO "Database is up to date, no migrations needed"
            fi
        else
            log INFO "Initializing database with migrations..."
            alembic upgrade head
            log INFO "Database initialization completed successfully"
        fi
    else
        log WARN "Alembic not found, skipping migrations"
    fi
}

# Initialize application
initialize_app() {
    log INFO "Initializing Trading System API..."
    
    # Create necessary directories
    mkdir -p /app/logs /tmp/models
    
    # Set proper permissions
    chmod 755 /app/logs /tmp/models
    
    # Initialize ML models if needed
    if [[ "${ENVIRONMENT:-}" == "production" ]]; then
        log INFO "Initializing ML models for production..."
        python -c "
from app.ml.infrastructure.model_manager import ModelManager
try:
    manager = ModelManager()
    manager.initialize()
    print('ML models initialized successfully')
except Exception as e:
    print(f'ML model initialization warning: {e}')
" || log WARN "ML model initialization failed, continuing without ML features"
    fi
    
    log INFO "Application initialization completed"
}

# Health check function
health_check() {
    local max_attempts=10
    local attempt=1
    
    log INFO "Performing application health check..."
    
    while [[ $attempt -le $max_attempts ]]; do
        if curl -f -s http://localhost:8000/api/v1/health/basic &> /dev/null; then
            log INFO "Application health check passed"
            return 0
        fi
        
        log DEBUG "Health check attempt $attempt/$max_attempts failed, retrying in 3 seconds..."
        sleep 3
        ((attempt++))
    done
    
    log WARN "Application health check failed after $max_attempts attempts"
    return 1
}

# Main startup sequence
main() {
    log INFO "Starting Trading System API production server..."
    log INFO "Environment: ${ENVIRONMENT:-development}"
    log INFO "Python version: $(python --version)"
    log INFO "Working directory: $(pwd)"
    
    # Validation and checks
    validate_environment
    check_database
    check_redis
    
    # Application setup
    run_migrations
    initialize_app
    
    # Start the application
    log INFO "Starting application server with command: $*"
    
    # Execute the main command in background
    "$@" &
    API_PID=$!
    
    # Wait a moment for the server to start
    sleep 5
    
    # Perform health check
    if health_check; then
        log INFO "Trading System API started successfully (PID: $API_PID)"
    else
        log WARN "Health check failed, but server appears to be running"
    fi
    
    # Wait for the main process
    wait $API_PID
    local exit_code=$?
    
    log INFO "Trading System API server exited with code: $exit_code"
    exit $exit_code
}

# Handle different startup modes
case "${1:-}" in
    "gunicorn")
        # Production mode with Gunicorn
        main "$@"
        ;;
    "uvicorn")
        # Development mode with Uvicorn
        log INFO "Starting in development mode with Uvicorn..."
        main "$@"
        ;;
    "bash"|"sh")
        # Shell access for debugging
        log INFO "Starting interactive shell..."
        exec "$@"
        ;;
    "python")
        # Direct Python execution
        log INFO "Executing Python command..."
        exec "$@"
        ;;
    *)
        # Default: run the provided command
        if [[ $# -eq 0 ]]; then
            error_exit "No command provided. Use 'gunicorn', 'uvicorn', 'bash', or provide a custom command."
        fi
        main "$@"
        ;;
esac
