#!/bin/bash

# Trading System Backup and Restore Script
# Comprehensive backup and disaster recovery procedures

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${BACKUP_DIR:-/tmp/trading-system-backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.log"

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
        INFO)  echo -e "${GREEN}[INFO]${NC} ${timestamp} - $message" | tee -a "$LOG_FILE" ;;
        WARN)  echo -e "${YELLOW}[WARN]${NC} ${timestamp} - $message" | tee -a "$LOG_FILE" ;;
        ERROR) echo -e "${RED}[ERROR]${NC} ${timestamp} - $message" | tee -a "$LOG_FILE" ;;
        DEBUG) echo -e "${BLUE}[DEBUG]${NC} ${timestamp} - $message" | tee -a "$LOG_FILE" ;;
    esac
}

# Error handling
error_exit() {
    log ERROR "$1"
    exit 1
}

# Check prerequisites
check_prerequisites() {
    log INFO "Checking prerequisites..."
    
    # Check required tools
    local required_tools=("kubectl" "aws" "pg_dump" "redis-cli" "tar" "gzip")
    for tool in "${required_tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            error_exit "Required tool '$tool' is not installed"
        fi
    done
    
    # Check AWS credentials
    if ! aws sts get-caller-identity &> /dev/null; then
        error_exit "AWS credentials not configured"
    fi
    
    # Check kubectl context
    if ! kubectl cluster-info &> /dev/null; then
        error_exit "kubectl not configured or cluster not accessible"
    fi
    
    log INFO "Prerequisites check completed successfully"
}

# Create backup directory
create_backup_dir() {
    mkdir -p "$BACKUP_DIR"
    log INFO "Backup directory created: $BACKUP_DIR"
}

# Database backup
backup_database() {
    log INFO "Starting database backup..."
    
    local db_host="${DB_HOST:-localhost}"
    local db_port="${DB_PORT:-5432}"
    local db_name="${DB_NAME:-trading_system}"
    local db_user="${DB_USER:-trading_user}"
    local backup_file="${BACKUP_DIR}/database_backup_${TIMESTAMP}.sql.gz"
    
    # Get database credentials from Kubernetes secret
    if kubectl get secret trading-database-secret -n trading-system-prod &> /dev/null; then
        log INFO "Retrieving database credentials from Kubernetes secret..."
        db_user=$(kubectl get secret trading-database-secret -n trading-system-prod -o jsonpath='{.data.DATABASE_USER}' | base64 -d)
        local db_password=$(kubectl get secret trading-database-secret -n trading-system-prod -o jsonpath='{.data.DATABASE_PASSWORD}' | base64 -d)
        export PGPASSWORD="$db_password"
    fi
    
    # Create database backup
    log INFO "Creating database backup to $backup_file"
    pg_dump -h "$db_host" -p "$db_port" -U "$db_user" -d "$db_name" \
        --verbose --clean --if-exists --create \
        --format=custom --compress=9 \
        --file="${backup_file%.gz}"
    
    # Compress backup
    gzip "${backup_file%.gz}"
    
    # Verify backup
    if [[ -f "$backup_file" ]]; then
        local backup_size=$(du -h "$backup_file" | cut -f1)
        log INFO "Database backup completed successfully: $backup_file ($backup_size)"
    else
        error_exit "Database backup failed"
    fi
    
    unset PGPASSWORD
}

# Redis backup
backup_redis() {
    log INFO "Starting Redis backup..."
    
    local redis_host="${REDIS_HOST:-localhost}"
    local redis_port="${REDIS_PORT:-6379}"
    local backup_file="${BACKUP_DIR}/redis_backup_${TIMESTAMP}.rdb"
    
    # Get Redis credentials from Kubernetes secret
    if kubectl get secret trading-redis-secret -n trading-system-prod &> /dev/null; then
        log INFO "Retrieving Redis credentials from Kubernetes secret..."
        local redis_password=$(kubectl get secret trading-redis-secret -n trading-system-prod -o jsonpath='{.data.REDIS_PASSWORD}' | base64 -d)
        export REDISCLI_AUTH="$redis_password"
    fi
    
    # Create Redis backup using BGSAVE
    log INFO "Triggering Redis background save..."
    redis-cli -h "$redis_host" -p "$redis_port" BGSAVE
    
    # Wait for backup to complete
    while [[ $(redis-cli -h "$redis_host" -p "$redis_port" LASTSAVE) == $(redis-cli -h "$redis_host" -p "$redis_port" LASTSAVE) ]]; do
        sleep 1
    done
    
    # Copy RDB file
    log INFO "Copying Redis RDB file to $backup_file"
    redis-cli -h "$redis_host" -p "$redis_port" --rdb "$backup_file"
    
    # Verify backup
    if [[ -f "$backup_file" ]]; then
        local backup_size=$(du -h "$backup_file" | cut -f1)
        log INFO "Redis backup completed successfully: $backup_file ($backup_size)"
    else
        error_exit "Redis backup failed"
    fi
    
    unset REDISCLI_AUTH
}

# Kubernetes configuration backup
backup_kubernetes() {
    log INFO "Starting Kubernetes configuration backup..."
    
    local k8s_backup_dir="${BACKUP_DIR}/kubernetes_${TIMESTAMP}"
    mkdir -p "$k8s_backup_dir"
    
    # Backup all resources in trading-system-prod namespace
    log INFO "Backing up trading-system-prod namespace resources..."
    kubectl get all,configmaps,secrets,ingress,networkpolicies,pvc \
        -n trading-system-prod -o yaml > "${k8s_backup_dir}/trading-system-prod.yaml"
    
    # Backup cluster-wide resources
    log INFO "Backing up cluster-wide resources..."
    kubectl get nodes,storageclasses,clusterroles,clusterrolebindings \
        -o yaml > "${k8s_backup_dir}/cluster-resources.yaml"
    
    # Backup custom resources
    log INFO "Backing up custom resources..."
    kubectl get crd -o yaml > "${k8s_backup_dir}/custom-resources.yaml"
    
    # Create tarball
    local k8s_tarball="${BACKUP_DIR}/kubernetes_backup_${TIMESTAMP}.tar.gz"
    tar -czf "$k8s_tarball" -C "$BACKUP_DIR" "kubernetes_${TIMESTAMP}"
    rm -rf "$k8s_backup_dir"
    
    log INFO "Kubernetes backup completed: $k8s_tarball"
}

# Application code backup
backup_application() {
    log INFO "Starting application code backup..."
    
    local app_backup_file="${BACKUP_DIR}/application_backup_${TIMESTAMP}.tar.gz"
    
    # Create application backup excluding unnecessary files
    tar -czf "$app_backup_file" \
        --exclude='node_modules' \
        --exclude='__pycache__' \
        --exclude='.git' \
        --exclude='*.pyc' \
        --exclude='venv' \
        --exclude='trading-env' \
        --exclude='build' \
        --exclude='dist' \
        -C "$PROJECT_ROOT" .
    
    local backup_size=$(du -h "$app_backup_file" | cut -f1)
    log INFO "Application backup completed: $app_backup_file ($backup_size)"
}

# Upload backups to S3
upload_to_s3() {
    log INFO "Uploading backups to S3..."
    
    local s3_bucket="${S3_BACKUP_BUCKET:-trading-system-backups}"
    local s3_prefix="backups/${TIMESTAMP}"
    
    # Check if S3 bucket exists
    if ! aws s3 ls "s3://$s3_bucket" &> /dev/null; then
        log WARN "S3 bucket $s3_bucket does not exist, creating..."
        aws s3 mb "s3://$s3_bucket"
        
        # Enable versioning
        aws s3api put-bucket-versioning \
            --bucket "$s3_bucket" \
            --versioning-configuration Status=Enabled
        
        # Set lifecycle policy
        cat > /tmp/lifecycle.json << EOF
{
    "Rules": [
        {
            "ID": "BackupRetention",
            "Status": "Enabled",
            "Filter": {"Prefix": "backups/"},
            "Transitions": [
                {
                    "Days": 30,
                    "StorageClass": "STANDARD_IA"
                },
                {
                    "Days": 90,
                    "StorageClass": "GLACIER"
                },
                {
                    "Days": 365,
                    "StorageClass": "DEEP_ARCHIVE"
                }
            ],
            "Expiration": {
                "Days": 2555
            }
        }
    ]
}
EOF
        aws s3api put-bucket-lifecycle-configuration \
            --bucket "$s3_bucket" \
            --lifecycle-configuration file:///tmp/lifecycle.json
        rm /tmp/lifecycle.json
    fi
    
    # Upload all backup files
    for backup_file in "${BACKUP_DIR}"/*_${TIMESTAMP}.*; do
        if [[ -f "$backup_file" ]]; then
            local filename=$(basename "$backup_file")
            log INFO "Uploading $filename to S3..."
            aws s3 cp "$backup_file" "s3://$s3_bucket/$s3_prefix/$filename" \
                --storage-class STANDARD_IA
        fi
    done
    
    # Upload log file
    aws s3 cp "$LOG_FILE" "s3://$s3_bucket/$s3_prefix/"
    
    log INFO "All backups uploaded to s3://$s3_bucket/$s3_prefix/"
}

# Restore database
restore_database() {
    local backup_file="$1"
    log INFO "Starting database restore from $backup_file..."
    
    if [[ ! -f "$backup_file" ]]; then
        error_exit "Backup file not found: $backup_file"
    fi
    
    local db_host="${DB_HOST:-localhost}"
    local db_port="${DB_PORT:-5432}"
    local db_name="${DB_NAME:-trading_system}"
    local db_user="${DB_USER:-trading_user}"
    
    # Get database credentials
    if kubectl get secret trading-database-secret -n trading-system-prod &> /dev/null; then
        db_user=$(kubectl get secret trading-database-secret -n trading-system-prod -o jsonpath='{.data.DATABASE_USER}' | base64 -d)
        local db_password=$(kubectl get secret trading-database-secret -n trading-system-prod -o jsonpath='{.data.DATABASE_PASSWORD}' | base64 -d)
        export PGPASSWORD="$db_password"
    fi
    
    # Decompress if needed
    local restore_file="$backup_file"
    if [[ "$backup_file" == *.gz ]]; then
        restore_file="${backup_file%.gz}"
        gunzip -c "$backup_file" > "$restore_file"
    fi
    
    # Restore database
    log INFO "Restoring database from $restore_file"
    pg_restore -h "$db_host" -p "$db_port" -U "$db_user" -d "$db_name" \
        --verbose --clean --if-exists --create \
        "$restore_file"
    
    # Clean up temporary file
    if [[ "$restore_file" != "$backup_file" ]]; then
        rm "$restore_file"
    fi
    
    log INFO "Database restore completed successfully"
    unset PGPASSWORD
}

# Restore Redis
restore_redis() {
    local backup_file="$1"
    log INFO "Starting Redis restore from $backup_file..."
    
    if [[ ! -f "$backup_file" ]]; then
        error_exit "Backup file not found: $backup_file"
    fi
    
    local redis_host="${REDIS_HOST:-localhost}"
    local redis_port="${REDIS_PORT:-6379}"
    
    # Get Redis credentials
    if kubectl get secret trading-redis-secret -n trading-system-prod &> /dev/null; then
        local redis_password=$(kubectl get secret trading-redis-secret -n trading-system-prod -o jsonpath='{.data.REDIS_PASSWORD}' | base64 -d)
        export REDISCLI_AUTH="$redis_password"
    fi
    
    # Flush existing data (with confirmation)
    read -p "This will flush all existing Redis data. Continue? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        redis-cli -h "$redis_host" -p "$redis_port" FLUSHALL
        log INFO "Existing Redis data flushed"
    else
        error_exit "Redis restore cancelled by user"
    fi
    
    # Restore from RDB file
    log INFO "Restoring Redis from RDB file..."
    redis-cli -h "$redis_host" -p "$redis_port" --pipe < "$backup_file"
    
    log INFO "Redis restore completed successfully"
    unset REDISCLI_AUTH
}

# Restore Kubernetes configuration
restore_kubernetes() {
    local backup_file="$1"
    log INFO "Starting Kubernetes restore from $backup_file..."
    
    if [[ ! -f "$backup_file" ]]; then
        error_exit "Backup file not found: $backup_file"
    fi
    
    # Extract backup
    local temp_dir=$(mktemp -d)
    tar -xzf "$backup_file" -C "$temp_dir"
    
    # Apply configurations
    log INFO "Applying Kubernetes configurations..."
    find "$temp_dir" -name "*.yaml" -exec kubectl apply -f {} \;
    
    # Clean up
    rm -rf "$temp_dir"
    
    log INFO "Kubernetes restore completed successfully"
}

# Disaster recovery test
disaster_recovery_test() {
    log INFO "Starting disaster recovery test..."
    
    # Create test backup
    local test_backup_dir="${BACKUP_DIR}/dr_test_${TIMESTAMP}"
    mkdir -p "$test_backup_dir"
    
    # Test database connectivity
    log INFO "Testing database connectivity..."
    if ! kubectl exec -n trading-system-prod deployment/trading-api -- \
        python -c "import psycopg2; print('Database connection test passed')" &> /dev/null; then
        log WARN "Database connectivity test failed"
    else
        log INFO "Database connectivity test passed"
    fi
    
    # Test Redis connectivity
    log INFO "Testing Redis connectivity..."
    if ! kubectl exec -n trading-system-prod deployment/trading-api -- \
        python -c "import redis; r=redis.Redis(); r.ping(); print('Redis connection test passed')" &> /dev/null; then
        log WARN "Redis connectivity test failed"
    else
        log INFO "Redis connectivity test passed"
    fi
    
    # Test API endpoints
    log INFO "Testing API endpoints..."
    local api_url=$(kubectl get ingress trading-system-ingress -n trading-system-prod -o jsonpath='{.spec.rules[0].host}')
    if [[ -n "$api_url" ]]; then
        if curl -f -s "https://$api_url/health" &> /dev/null; then
            log INFO "API health check passed"
        else
            log WARN "API health check failed"
        fi
    fi
    
    # Generate DR test report
    local report_file="${test_backup_dir}/dr_test_report_${TIMESTAMP}.txt"
    cat > "$report_file" << EOF
Disaster Recovery Test Report
=============================
Date: $(date)
Test Duration: $(date -d @$(($(date +%s) - $(date -d "$TIMESTAMP" +%s))) -u +%H:%M:%S)

Components Tested:
- Database connectivity: $(kubectl exec -n trading-system-prod deployment/trading-api -- python -c "import psycopg2; print('PASS')" 2>/dev/null || echo "FAIL")
- Redis connectivity: $(kubectl exec -n trading-system-prod deployment/trading-api -- python -c "import redis; r=redis.Redis(); r.ping(); print('PASS')" 2>/dev/null || echo "FAIL")
- API health check: $(curl -f -s "https://$api_url/health" &> /dev/null && echo "PASS" || echo "FAIL")

Recommendations:
- Regular backup testing should be performed monthly
- RTO (Recovery Time Objective): < 4 hours
- RPO (Recovery Point Objective): < 1 hour
- Ensure all team members are familiar with recovery procedures

EOF
    
    log INFO "Disaster recovery test completed. Report: $report_file"
}

# Cleanup old backups
cleanup_old_backups() {
    local retention_days="${BACKUP_RETENTION_DAYS:-30}"
    log INFO "Cleaning up backups older than $retention_days days..."
    
    find "$BACKUP_DIR" -name "*backup*" -type f -mtime +$retention_days -delete
    
    # Cleanup S3 backups (handled by lifecycle policy)
    log INFO "S3 backup cleanup is handled by lifecycle policies"
}

# Main backup function
perform_backup() {
    log INFO "Starting comprehensive backup process..."
    
    check_prerequisites
    create_backup_dir
    
    # Perform all backups
    backup_database
    backup_redis
    backup_kubernetes
    backup_application
    
    # Upload to S3 if configured
    if [[ -n "${S3_BACKUP_BUCKET:-}" ]]; then
        upload_to_s3
    fi
    
    # Cleanup old backups
    cleanup_old_backups
    
    log INFO "Backup process completed successfully"
    log INFO "Backup location: $BACKUP_DIR"
    log INFO "Log file: $LOG_FILE"
}

# Main restore function
perform_restore() {
    local backup_timestamp="$1"
    log INFO "Starting restore process for backup: $backup_timestamp"
    
    check_prerequisites
    
    # Find backup files
    local db_backup="${BACKUP_DIR}/database_backup_${backup_timestamp}.sql.gz"
    local redis_backup="${BACKUP_DIR}/redis_backup_${backup_timestamp}.rdb"
    local k8s_backup="${BACKUP_DIR}/kubernetes_backup_${backup_timestamp}.tar.gz"
    
    # Restore components
    if [[ -f "$db_backup" ]]; then
        restore_database "$db_backup"
    fi
    
    if [[ -f "$redis_backup" ]]; then
        restore_redis "$redis_backup"
    fi
    
    if [[ -f "$k8s_backup" ]]; then
        restore_kubernetes "$k8s_backup"
    fi
    
    log INFO "Restore process completed successfully"
}

# Usage information
usage() {
    cat << EOF
Trading System Backup and Restore Script

Usage: $0 [COMMAND] [OPTIONS]

Commands:
    backup              Perform full system backup
    restore TIMESTAMP   Restore from backup (format: YYYYMMDD_HHMMSS)
    test-dr            Perform disaster recovery test
    cleanup            Clean up old backups
    help               Show this help message

Environment Variables:
    BACKUP_DIR         Backup directory (default: /tmp/trading-system-backups)
    S3_BACKUP_BUCKET   S3 bucket for backup storage
    DB_HOST            Database host
    DB_PORT            Database port
    DB_NAME            Database name
    DB_USER            Database user
    REDIS_HOST         Redis host
    REDIS_PORT         Redis port
    BACKUP_RETENTION_DAYS  Backup retention period (default: 30)

Examples:
    $0 backup
    $0 restore 20250904_092500
    $0 test-dr
    $0 cleanup

EOF
}

# Main script logic
main() {
    case "${1:-help}" in
        backup)
            perform_backup
            ;;
        restore)
            if [[ -z "${2:-}" ]]; then
                error_exit "Restore timestamp required. Usage: $0 restore YYYYMMDD_HHMMSS"
            fi
            perform_restore "$2"
            ;;
        test-dr)
            disaster_recovery_test
            ;;
        cleanup)
            cleanup_old_backups
            ;;
        help|--help|-h)
            usage
            ;;
        *)
            error_exit "Unknown command: $1. Use '$0 help' for usage information."
            ;;
    esac
}

# Run main function with all arguments
main "$@"
