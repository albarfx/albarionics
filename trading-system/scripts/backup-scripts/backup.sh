#!/bin/bash

# Production Backup Script for Trading System
# Performs automated backups of PostgreSQL, Redis, and application data

set -euo pipefail

# Configuration
BACKUP_DIR="/backups"
POSTGRES_BACKUP_DIR="${BACKUP_DIR}/postgres"
REDIS_BACKUP_DIR="${BACKUP_DIR}/redis"
LOG_DIR="${BACKUP_DIR}/logs"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RETENTION_DAYS=${BACKUP_RETENTION_DAYS:-7}

# Database connection details
POSTGRES_HOST=${POSTGRES_HOST:-postgres}
POSTGRES_PORT=${POSTGRES_PORT:-5432}
POSTGRES_DB=${POSTGRES_DB:-trading_system}
POSTGRES_USER=${POSTGRES_USER:-trading_user}
REDIS_HOST=${REDIS_HOST:-redis}
REDIS_PORT=${REDIS_PORT:-6379}

# AWS S3 configuration (optional)
S3_BUCKET=${S3_BACKUP_BUCKET:-""}
AWS_REGION=${AWS_REGION:-"us-east-1"}

# Logging function
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "${LOG_DIR}/backup_${TIMESTAMP}.log"
}

# Error handling
error_exit() {
    log "ERROR: $1"
    exit 1
}

# Create backup directories
create_directories() {
    log "Creating backup directories..."
    mkdir -p "${POSTGRES_BACKUP_DIR}" "${REDIS_BACKUP_DIR}" "${LOG_DIR}"
}

# PostgreSQL backup
backup_postgres() {
    log "Starting PostgreSQL backup..."
    
    local backup_file="${POSTGRES_BACKUP_DIR}/postgres_${TIMESTAMP}.sql.gz"
    
    # Wait for PostgreSQL to be ready
    until pg_isready -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}"; do
        log "Waiting for PostgreSQL to be ready..."
        sleep 5
    done
    
    # Create backup
    PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
        -h "${POSTGRES_HOST}" \
        -p "${POSTGRES_PORT}" \
        -U "${POSTGRES_USER}" \
        -d "${POSTGRES_DB}" \
        --verbose \
        --no-owner \
        --no-privileges \
        --format=custom \
        | gzip > "${backup_file}" || error_exit "PostgreSQL backup failed"
    
    log "PostgreSQL backup completed: ${backup_file}"
    
    # Verify backup
    if [[ -f "${backup_file}" && -s "${backup_file}" ]]; then
        log "PostgreSQL backup verification successful"
    else
        error_exit "PostgreSQL backup verification failed"
    fi
}

# Redis backup
backup_redis() {
    log "Starting Redis backup..."
    
    local backup_file="${REDIS_BACKUP_DIR}/redis_${TIMESTAMP}.rdb.gz"
    
    # Wait for Redis to be ready
    until redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" ping > /dev/null 2>&1; do
        log "Waiting for Redis to be ready..."
        sleep 5
    done
    
    # Trigger Redis save
    redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" BGSAVE || error_exit "Redis BGSAVE failed"
    
    # Wait for background save to complete
    while [[ $(redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" LASTSAVE) -eq $(redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" LASTSAVE) ]]; do
        sleep 1
    done
    
    # Copy and compress RDB file
    redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" --rdb - | gzip > "${backup_file}" || error_exit "Redis backup failed"
    
    log "Redis backup completed: ${backup_file}"
    
    # Verify backup
    if [[ -f "${backup_file}" && -s "${backup_file}" ]]; then
        log "Redis backup verification successful"
    else
        error_exit "Redis backup verification failed"
    fi
}

# Upload to S3 (if configured)
upload_to_s3() {
    if [[ -n "${S3_BUCKET}" ]]; then
        log "Uploading backups to S3..."
        
        # Upload PostgreSQL backup
        aws s3 cp "${POSTGRES_BACKUP_DIR}/postgres_${TIMESTAMP}.sql.gz" \
            "s3://${S3_BUCKET}/postgres/" \
            --region "${AWS_REGION}" || log "WARNING: PostgreSQL S3 upload failed"
        
        # Upload Redis backup
        aws s3 cp "${REDIS_BACKUP_DIR}/redis_${TIMESTAMP}.rdb.gz" \
            "s3://${S3_BUCKET}/redis/" \
            --region "${AWS_REGION}" || log "WARNING: Redis S3 upload failed"
        
        log "S3 upload completed"
    else
        log "S3 backup not configured, skipping upload"
    fi
}

# Cleanup old backups
cleanup_old_backups() {
    log "Cleaning up backups older than ${RETENTION_DAYS} days..."
    
    # Local cleanup
    find "${POSTGRES_BACKUP_DIR}" -name "postgres_*.sql.gz" -mtime +${RETENTION_DAYS} -delete || true
    find "${REDIS_BACKUP_DIR}" -name "redis_*.rdb.gz" -mtime +${RETENTION_DAYS} -delete || true
    find "${LOG_DIR}" -name "backup_*.log" -mtime +${RETENTION_DAYS} -delete || true
    
    # S3 cleanup (if configured)
    if [[ -n "${S3_BUCKET}" ]]; then
        local cutoff_date=$(date -d "${RETENTION_DAYS} days ago" +%Y-%m-%d)
        aws s3 ls "s3://${S3_BUCKET}/postgres/" --recursive | \
            awk '$1 < "'${cutoff_date}'" {print $4}' | \
            xargs -I {} aws s3 rm "s3://${S3_BUCKET}/{}" || true
        
        aws s3 ls "s3://${S3_BUCKET}/redis/" --recursive | \
            awk '$1 < "'${cutoff_date}'" {print $4}' | \
            xargs -I {} aws s3 rm "s3://${S3_BUCKET}/{}" || true
    fi
    
    log "Cleanup completed"
}

# Health check
health_check() {
    log "Performing health check..."
    
    # Check if recent backups exist
    local postgres_backup_count=$(find "${POSTGRES_BACKUP_DIR}" -name "postgres_*.sql.gz" -mtime -1 | wc -l)
    local redis_backup_count=$(find "${REDIS_BACKUP_DIR}" -name "redis_*.rdb.gz" -mtime -1 | wc -l)
    
    if [[ ${postgres_backup_count} -eq 0 ]]; then
        error_exit "No recent PostgreSQL backups found"
    fi
    
    if [[ ${redis_backup_count} -eq 0 ]]; then
        error_exit "No recent Redis backups found"
    fi
    
    log "Health check passed"
}

# Main execution
main() {
    log "Starting backup process..."
    
    create_directories
    backup_postgres
    backup_redis
    upload_to_s3
    cleanup_old_backups
    health_check
    
    log "Backup process completed successfully"
}

# Execute main function
main "$@"
