-- Database initialization script for MT5 Trading System
-- This script runs when the PostgreSQL container starts

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Create custom types
CREATE TYPE order_type_enum AS ENUM ('buy', 'sell');
CREATE TYPE order_status_enum AS ENUM ('pending', 'open', 'closed', 'cancelled', 'rejected');
CREATE TYPE account_type_enum AS ENUM ('demo', 'live');

-- Create indexes for better performance on time-series data
-- These will be used by the SQLAlchemy models

-- Function to create partitioned tables for time-series data
CREATE OR REPLACE FUNCTION create_monthly_partition(
    table_name TEXT,
    start_date DATE
) RETURNS VOID AS $$
DECLARE
    partition_name TEXT;
    start_month TEXT;
    end_month TEXT;
BEGIN
    start_month := to_char(start_date, 'YYYY_MM');
    end_month := to_char(start_date + INTERVAL '1 month', 'YYYY_MM');
    partition_name := table_name || '_' || start_month;
    
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I PARTITION OF %I
                    FOR VALUES FROM (%L) TO (%L)',
                   partition_name, table_name, start_date, start_date + INTERVAL '1 month');
END;
$$ LANGUAGE plpgsql;

-- Grant permissions to trading user
GRANT ALL PRIVILEGES ON DATABASE trading_dev TO trading;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO trading;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO trading;
GRANT USAGE ON SCHEMA public TO trading;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO trading;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO trading;

-- Optimize PostgreSQL settings for trading workload
-- These complement the settings in docker-compose.yml
ALTER SYSTEM SET log_statement = 'mod';
ALTER SYSTEM SET log_min_duration_statement = 1000;
ALTER SYSTEM SET log_checkpoints = on;
ALTER SYSTEM SET log_connections = on;
ALTER SYSTEM SET log_disconnections = on;
ALTER SYSTEM SET log_lock_waits = on;

-- Create a function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create a function for generating correlation IDs
CREATE OR REPLACE FUNCTION generate_correlation_id()
RETURNS TEXT AS $$
BEGIN
    RETURN 'corr_' || replace(uuid_generate_v4()::text, '-', '');
END;
$$ LANGUAGE plpgsql;

COMMIT;
