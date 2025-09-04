#!/bin/bash

# Production Deployment Script for Trading System
# Manages Docker Compose production deployment

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "${SCRIPT_DIR}")"
COMPOSE_FILE="${PROJECT_ROOT}/docker-compose.prod.yml"
ENV_FILE="${PROJECT_ROOT}/.env.prod"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Error handling
error_exit() {
    log_error "$1"
    exit 1
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if Docker is installed and running
    if ! command -v docker &> /dev/null; then
        error_exit "Docker is not installed"
    fi
    
    if ! docker info &> /dev/null; then
        error_exit "Docker daemon is not running"
    fi
    
    # Check if Docker Compose is available
    if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
        error_exit "Docker Compose is not installed"
    fi
    
    # Check if required files exist
    if [[ ! -f "${COMPOSE_FILE}" ]]; then
        error_exit "Docker Compose file not found: ${COMPOSE_FILE}"
    fi
    
    if [[ ! -f "${ENV_FILE}" ]]; then
        error_exit "Environment file not found: ${ENV_FILE}"
    fi
    
    log_success "Prerequisites check passed"
}

# Validate environment configuration
validate_environment() {
    log_info "Validating environment configuration..."
    
    # Source environment file
    set -a
    source "${ENV_FILE}"
    set +a
    
    # Check critical environment variables
    local required_vars=(
        "POSTGRES_PASSWORD"
        "JWT_SECRET_KEY"
        "REDIS_PASSWORD"
        "MT5_LOGIN"
        "MT5_PASSWORD"
        "MT5_SERVER"
    )
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            error_exit "Required environment variable ${var} is not set"
        fi
    done
    
    log_success "Environment validation passed"
}

# Build production images
build_images() {
    log_info "Building production images..."
    
    cd "${PROJECT_ROOT}"
    
    # Build API image
    log_info "Building API production image..."
    docker build -f api/Dockerfile.prod -t trading-system-api:prod ./api || error_exit "Failed to build API image"
    
    # Build web dashboard image
    log_info "Building web dashboard production image..."
    docker build -f web-dashboard/Dockerfile.prod -t trading-system-web:prod ./web-dashboard || error_exit "Failed to build web dashboard image"
    
    # Build backup image
    log_info "Building backup image..."
    docker build -f scripts/Dockerfile.backup -t trading-system-backup:prod ./scripts || error_exit "Failed to build backup image"
    
    log_success "All images built successfully"
}

# Deploy services
deploy_services() {
    log_info "Deploying production services..."
    
    cd "${PROJECT_ROOT}"
    
    # Create external networks if they don't exist
    docker network create trading-network 2>/dev/null || true
    docker network create monitoring-network 2>/dev/null || true
    
    # Deploy with Docker Compose
    if command -v docker-compose &> /dev/null; then
        docker-compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" up -d
    else
        docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" up -d
    fi
    
    log_success "Services deployed successfully"
}

# Wait for services to be healthy
wait_for_services() {
    log_info "Waiting for services to be healthy..."
    
    local max_attempts=60
    local attempt=0
    
    while [[ ${attempt} -lt ${max_attempts} ]]; do
        local healthy_services=0
        local total_services=0
        
        # Check service health
        if command -v docker-compose &> /dev/null; then
            local services=$(docker-compose -f "${COMPOSE_FILE}" ps --services)
        else
            local services=$(docker compose -f "${COMPOSE_FILE}" ps --services)
        fi
        
        for service in ${services}; do
            total_services=$((total_services + 1))
            local container_id=$(docker ps -q -f "name=${service}")
            
            if [[ -n "${container_id}" ]]; then
                local health_status=$(docker inspect --format='{{.State.Health.Status}}' "${container_id}" 2>/dev/null || echo "unknown")
                
                if [[ "${health_status}" == "healthy" ]] || [[ "${health_status}" == "unknown" ]]; then
                    healthy_services=$((healthy_services + 1))
                fi
            fi
        done
        
        log_info "Healthy services: ${healthy_services}/${total_services}"
        
        if [[ ${healthy_services} -eq ${total_services} ]]; then
            log_success "All services are healthy"
            return 0
        fi
        
        attempt=$((attempt + 1))
        sleep 10
    done
    
    log_warning "Some services may not be fully healthy yet"
}

# Run post-deployment checks
post_deployment_checks() {
    log_info "Running post-deployment checks..."
    
    # Check API health
    local api_url="http://localhost/api/health"
    if curl -f -s "${api_url}" > /dev/null; then
        log_success "API health check passed"
    else
        log_warning "API health check failed"
    fi
    
    # Check web dashboard
    local web_url="http://localhost"
    if curl -f -s "${web_url}" > /dev/null; then
        log_success "Web dashboard health check passed"
    else
        log_warning "Web dashboard health check failed"
    fi
    
    # Check monitoring
    local grafana_url="http://localhost/grafana"
    if curl -f -s "${grafana_url}" > /dev/null; then
        log_success "Grafana health check passed"
    else
        log_warning "Grafana health check failed"
    fi
    
    log_info "Post-deployment checks completed"
}

# Show deployment status
show_status() {
    log_info "Deployment Status:"
    echo "===================="
    
    cd "${PROJECT_ROOT}"
    
    if command -v docker-compose &> /dev/null; then
        docker-compose -f "${COMPOSE_FILE}" ps
    else
        docker compose -f "${COMPOSE_FILE}" ps
    fi
    
    echo ""
    log_info "Access URLs:"
    echo "- Web Dashboard: http://localhost"
    echo "- API Documentation: http://localhost/api/docs"
    echo "- Grafana Monitoring: http://localhost/grafana"
    echo "- Prometheus Metrics: http://localhost/prometheus"
}

# Main deployment function
main() {
    log_info "Starting production deployment..."
    
    check_prerequisites
    validate_environment
    build_images
    deploy_services
    wait_for_services
    post_deployment_checks
    show_status
    
    log_success "Production deployment completed successfully!"
}

# Handle script arguments
case "${1:-deploy}" in
    "deploy")
        main
        ;;
    "build")
        check_prerequisites
        build_images
        ;;
    "up")
        check_prerequisites
        validate_environment
        deploy_services
        ;;
    "status")
        show_status
        ;;
    "logs")
        cd "${PROJECT_ROOT}"
        if command -v docker-compose &> /dev/null; then
            docker-compose -f "${COMPOSE_FILE}" logs -f "${2:-}"
        else
            docker compose -f "${COMPOSE_FILE}" logs -f "${2:-}"
        fi
        ;;
    "down")
        cd "${PROJECT_ROOT}"
        if command -v docker-compose &> /dev/null; then
            docker-compose -f "${COMPOSE_FILE}" down
        else
            docker compose -f "${COMPOSE_FILE}" down
        fi
        ;;
    "restart")
        cd "${PROJECT_ROOT}"
        if command -v docker-compose &> /dev/null; then
            docker-compose -f "${COMPOSE_FILE}" restart "${2:-}"
        else
            docker compose -f "${COMPOSE_FILE}" restart "${2:-}"
        fi
        ;;
    *)
        echo "Usage: $0 {deploy|build|up|status|logs|down|restart} [service]"
        echo ""
        echo "Commands:"
        echo "  deploy  - Full deployment (build + up + checks)"
        echo "  build   - Build production images only"
        echo "  up      - Start services only"
        echo "  status  - Show deployment status"
        echo "  logs    - Show service logs"
        echo "  down    - Stop all services"
        echo "  restart - Restart services"
        exit 1
        ;;
esac
