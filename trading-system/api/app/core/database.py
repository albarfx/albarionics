"""
Database configuration and connection management for the MT5 Trading System.
Uses SQLAlchemy with async support for high-performance database operations.
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool, QueuePool
from sqlalchemy import event
from typing import AsyncGenerator
import logging
from contextlib import asynccontextmanager

from .config import settings

logger = logging.getLogger(__name__)

# Create the declarative base for all models
Base = declarative_base()

# Global engine instance
engine = None
async_session_factory = None


def create_database_engine():
    """Create and configure the database engine with optimizations for trading workloads."""
    global engine
    
    # Engine configuration for high-performance trading operations
    engine_kwargs = {
        "echo": settings.DATABASE_ECHO,
        "future": True,
        "pool_pre_ping": True,  # Verify connections before use
        "pool_recycle": settings.DATABASE_POOL_RECYCLE,  # Recycle connections every hour
    }
    
    # Configure connection pooling based on environment
    if settings.is_testing:
        # Use NullPool for testing to avoid connection issues
        engine_kwargs.update({
            "poolclass": NullPool,
        })
    else:
        # Use QueuePool for production/development with optimized settings
        engine_kwargs.update({
            "poolclass": QueuePool,
            "pool_size": settings.DATABASE_POOL_SIZE,
            "max_overflow": settings.DATABASE_MAX_OVERFLOW,
            "pool_timeout": settings.DATABASE_POOL_TIMEOUT,
        })
    
    engine = create_async_engine(
        settings.get_database_url(),
        **engine_kwargs
    )
    
    # Add event listeners for connection optimization
    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        """Set database-specific optimizations on connection."""
        if "postgresql" in settings.get_database_url():
            # PostgreSQL optimizations
            with dbapi_connection.cursor() as cursor:
                # Set timezone to UTC
                cursor.execute("SET timezone TO 'UTC'")
                # Optimize for trading workload
                cursor.execute("SET statement_timeout = '30s'")
                cursor.execute("SET lock_timeout = '10s'")
    
    logger.info(f"Database engine created with pool_size={settings.DATABASE_POOL_SIZE}")
    return engine


def create_session_factory():
    """Create the async session factory."""
    global async_session_factory
    
    if engine is None:
        create_database_engine()
    
    async_session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,  # Keep objects accessible after commit
        autoflush=True,  # Automatically flush before queries
        autocommit=False,  # Explicit transaction control
    )
    
    logger.info("Async session factory created")
    return async_session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency function to get database session.
    Used with FastAPI's dependency injection system.
    """
    if async_session_factory is None:
        create_session_factory()
    
    async with async_session_factory() as session:
        try:
            yield session
        except Exception as e:
            logger.error(f"Database session error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for database sessions.
    Use this for manual session management outside of FastAPI dependencies.
    """
    if async_session_factory is None:
        create_session_factory()
    
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as e:
            logger.error(f"Database context error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_database():
    """Initialize database connection and create tables if needed."""
    try:
        # Create engine and session factory
        create_database_engine()
        create_session_factory()
        
        # Test database connection
        async with get_db_context() as session:
            await session.execute("SELECT 1")
            logger.info("Database connection established successfully")
        
        # Create tables (in production, use Alembic migrations instead)
        if settings.is_development:
            async with engine.begin() as conn:
                # Import all models to ensure they're registered
                from app.models import trading, market_data, risk  # noqa
                await conn.run_sync(Base.metadata.create_all)
                logger.info("Database tables created/updated")
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


async def close_database():
    """Close database connections gracefully."""
    global engine, async_session_factory
    
    if engine:
        await engine.dispose()
        logger.info("Database engine disposed")
    
    engine = None
    async_session_factory = None


class DatabaseHealthCheck:
    """Database health check utility for monitoring."""
    
    @staticmethod
    async def check_connection() -> bool:
        """Check if database connection is healthy."""
        try:
            async with get_db_context() as session:
                await session.execute("SELECT 1")
                return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False
    
    @staticmethod
    async def get_connection_info() -> dict:
        """Get database connection information for monitoring."""
        if engine is None:
            return {"status": "not_initialized"}
        
        pool = engine.pool
        return {
            "status": "initialized",
            "pool_size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
            "invalid": pool.invalid(),
        }


# Transaction decorator for service layer
def transactional(func):
    """
    Decorator to wrap service methods in database transactions.
    Automatically handles commit/rollback based on success/failure.
    """
    async def wrapper(*args, **kwargs):
        async with get_db_context() as session:
            # Inject session into kwargs if not present
            if 'session' not in kwargs:
                kwargs['session'] = session
            
            try:
                result = await func(*args, **kwargs)
                await session.commit()
                return result
            except Exception as e:
                await session.rollback()
                logger.error(f"Transaction failed in {func.__name__}: {e}")
                raise
    
    return wrapper


# Database utilities for trading operations
class DatabaseUtils:
    """Utility functions for database operations specific to trading."""
    
    @staticmethod
    async def execute_with_retry(session: AsyncSession, query, max_retries: int = 3):
        """Execute query with retry logic for handling temporary failures."""
        for attempt in range(max_retries):
            try:
                result = await session.execute(query)
                return result
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning(f"Query attempt {attempt + 1} failed: {e}")
                await session.rollback()
    
    @staticmethod
    async def bulk_insert_trades(session: AsyncSession, trades: list):
        """Optimized bulk insert for trade records."""
        try:
            session.add_all(trades)
            await session.flush()  # Get IDs without committing
            return trades
        except Exception as e:
            logger.error(f"Bulk insert failed: {e}")
            await session.rollback()
            raise
    
    @staticmethod
    async def get_active_positions_count(session: AsyncSession, account_id: str) -> int:
        """Get count of active positions for risk management."""
        from app.models.trading import Trade
        from sqlalchemy import func, select
        
        query = select(func.count(Trade.id)).where(
            Trade.account_id == account_id,
            Trade.status == "open"
        )
        result = await session.execute(query)
        return result.scalar() or 0
