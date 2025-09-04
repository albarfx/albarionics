#!/bin/bash

# Health check script for backup container
# Verifies that backup processes are working correctly

set -euo pipefail

BACKUP_DIR="/backups"
LOG_DIR="${BACKUP_DIR}/logs"

# Check if backup directories exist
if [[ ! -d "${BACKUP_DIR}/postgres" ]] || [[ ! -d "${BACKUP_DIR}/redis" ]] || [[ ! -d "${LOG_DIR}" ]]; then
    echo "ERROR: Backup directories not found"
    exit 1
fi

# Check for recent PostgreSQL backups (within last 25 hours)
postgres_backup_count=$(find "${BACKUP_DIR}/postgres" -name "postgres_*.sql.gz" -mtime -1 | wc -l)
if [[ ${postgres_backup_count} -eq 0 ]]; then
    echo "WARNING: No recent PostgreSQL backups found"
    exit 1
fi

# Check for recent Redis backups (within last 25 hours)
redis_backup_count=$(find "${BACKUP_DIR}/redis" -name "redis_*.rdb.gz" -mtime -1 | wc -l)
if [[ ${redis_backup_count} -eq 0 ]]; then
    echo "WARNING: No recent Redis backups found"
    exit 1
fi

# Check if backup process is running or has run recently
if [[ -f "${LOG_DIR}/backup_$(date +%Y%m%d)_"*.log ]]; then
    echo "Backup system healthy"
    exit 0
else
    # Check for any recent log files
    recent_logs=$(find "${LOG_DIR}" -name "backup_*.log" -mtime -1 | wc -l)
    if [[ ${recent_logs} -gt 0 ]]; then
        echo "Backup system healthy"
        exit 0
    else
        echo "WARNING: No recent backup logs found"
        exit 1
    fi
fi
