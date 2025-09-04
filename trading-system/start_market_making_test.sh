#!/bin/bash

# Market Making Test Startup Script
# Simple script to start the conservative market making strategy test

set -e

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

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "================================================================================"
echo "                    MARKET MAKING STRATEGY TEST LAUNCHER"
echo "================================================================================"
echo ""

# Check if we're in the right directory
if [[ ! -f "configs/market_making_test_config.json" ]]; then
    log_error "Configuration file not found. Please run this script from the trading-system directory."
    exit 1
fi

# Pre-flight checks
log_info "Performing pre-flight checks..."

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    log_error "Docker is not running. Please start Docker and try again."
    exit 1
fi
log_success "Docker is running"

# Check if trading system is running
if ! docker-compose -f docker-compose.dev.yml ps | grep -q "Up"; then
    log_warning "Trading system containers are not running. Starting them now..."
    docker-compose -f docker-compose.dev.yml up -d
    log_info "Waiting 30 seconds for services to start..."
    sleep 30
fi
log_success "Trading system containers are running"

# Check API health
log_info "Checking API health..."
if curl -s -f http://localhost:8000/api/v1/health/basic >/dev/null; then
    log_success "API is healthy"
else
    log_error "API health check failed. Please check the logs:"
    log_info "  docker-compose -f docker-compose.dev.yml logs trading-api"
    exit 1
fi

# Check Python environment
log_info "Checking Python environment..."
if ! python3 --version >/dev/null 2>&1; then
    log_error "Python 3 is not installed or not in PATH"
    exit 1
fi
log_success "Python 3 is available"

# Check required Python packages
log_info "Checking required Python packages..."
if ! python3 -c "import requests, pandas, asyncio" 2>/dev/null; then
    log_warning "Some required Python packages may be missing. Installing..."
    pip3 install requests pandas asyncio
fi
log_success "Required Python packages are available"

# Display configuration summary
log_info "Configuration Summary:"
echo "  - Strategy: Conservative Market Making"
echo "  - Phases: 3 (Micro → Mini → Full Testing)"
echo "  - Total Duration: ~23 days (can be stopped anytime)"
echo "  - Starting Symbol: EURUSD"
echo "  - Risk Limit: 2% daily loss maximum"
echo "  - Position Size: Starting with 0.01 lots"
echo ""

# Safety confirmation
log_warning "IMPORTANT SAFETY REMINDERS:"
echo "  ⚠️  This will execute REAL trades on your MT5 account"
echo "  ⚠️  Ensure you're using a demo account for first test"
echo "  ⚠️  Keep MT5 terminal running throughout the test"
echo "  ⚠️  Monitor the test actively, especially first 24 hours"
echo "  ⚠️  You can stop the test anytime with Ctrl+C"
echo ""

# Confirmation prompt
read -p "Do you want to proceed with the market making test? (y/N): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    log_info "Test cancelled by user"
    exit 0
fi

# Final MT5 check
log_info "Please ensure:"
echo "  1. MT5 terminal is running and logged in"
echo "  2. TradingBot.mq5 Expert Advisor is active"
echo "  3. Account has sufficient balance ($2,000+ recommended)"
echo "  4. Auto-trading is enabled in MT5"
echo ""

read -p "Are all MT5 requirements met? (y/N): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    log_warning "Please ensure MT5 is properly configured before starting the test"
    log_info "Refer to: docs/market_making_test_guide.md for detailed setup instructions"
    exit 0
fi

# Start the test
log_success "Starting Market Making Strategy Test..."
echo ""
log_info "The test will run in phases with automatic progression:"
echo "  Phase 1: Micro Testing (72 hours)"
echo "  Phase 2: Mini Lot Testing (168 hours)" 
echo "  Phase 3: Full Conservative Testing (336 hours)"
echo ""
log_info "Real-time progress will be displayed below..."
log_info "Press Ctrl+C to stop the test at any time"
echo ""

# Run the test
python3 scripts/run_market_making_test.py

# Check exit status
if [[ $? -eq 0 ]]; then
    log_success "Market Making Test completed successfully!"
    log_info "Check the generated report file for detailed results"
else
    log_error "Market Making Test failed or was interrupted"
    log_info "Check market_making_test.log for detailed error information"
fi

echo ""
echo "================================================================================"
echo "                           TEST EXECUTION COMPLETE"
echo "================================================================================"
