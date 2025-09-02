"""
High Availability Database configuration for the MT5 Trading System.
Enhanced connection pooling, load balancing, and failover capabilities.
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import QueuePool, StaticPool
from sqlalchemy import event, text, create_engine
from typing import AsyncGenerator, Optional, Dict, Any
import logging
import asyncio
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
import json

from .config import settings

logger = logging.getLogger(__name__)

# Create the declarative base for all models
Base = declarative_base()

@dataclass
class DatabaseConfig:
    """Database configuration for high availability setup."""
    primary_url: str
    read_replicas: list[str] = None
    pool_size: int = 25
    max_overflow: int = 50
    pool_timeout: int = 20
    pool_recycle: int = 1800  # 30 minutes
    pool_pre_ping: bool = True
    echo: bool = False
    connect_timeout: int = 10
    command_timeout: int = 30


class DatabaseConnectionManager:
    """High availability database connection manager with load balancing."""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.primary_engine = None
        self.read_engines = []
        self.primary_session_factory = None
        self.read_session_factories = []
        self.connection_stats = {
            'primary': {'connections': 0, 'errors': 0, 'last_error': None},
            'replicas': {}
        }
        self._current_read_index = 0
        
    async def initialize(self):
        """Initialize all database connections."""
        await self._create_primary_engine()
        await self._create_read_engines()
        await self._setup_connection_monitoring()
        logger.info("High availability database connections initialized")
    
    async def _create_primary_engine(self):
        """Create primary database engine for write operations."""
        engine_kwargs = {
            "echo": self.config.echo,
            "future": True,
            "pool_pre_ping": self.config.pool_pre_ping,
            "pool_recycle": self.config.pool_recycle,
            "poolclass": QueuePool,
            "pool_size": self.config.pool_size,
            "max_overflow": self.config.max_overflow,
            "pool_timeout": self.config.pool_timeout,
            "connect_args": {
                "connect_timeout": self.config.connect_timeout,
                "command_timeout": self.config.command_timeout,
                "server_settings": {
                    "application_name": "MT5_Trading_System_Primary",
                    "tcp_keepalives_idle": "600",
                    "tcp_keepalives_interval": "30",
                    "tcp_keepalives_count": "3"
                }
            }
        }
        
        self.primary_engine = create_async_engine(
            self.config.primary_url,
            **engine_kwargs
        )
        
        self.primary_session_factory = async_sessionmaker(
            self.primary_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=True,
            autocommit=False,
        )
        
        # Setup connection event listeners
        @event.listens_for(self.primary_engine.sync_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            if 'postgresql' in self.config.primary_url:
                with dbapi_connection.cursor() as cursor:
                    cursor.execute("SET statement_timeout = '30s'")
                    cursor.execute("SET lock_timeout = '10s'")
        
        logger.info(f"Primary database engine created with pool_size={self.config.pool_size}")
    
    async def _create_read_engines(self):
        """Create read replica engines for read operations."""
        if not self.config.read_replicas:
            # Use primary for reads if no replicas configured
            self.read_engines = [self.primary_engine]
            self.read_session_factories = [self.primary_session_factory]
            return
        
        for i, replica_url in enumerate(self.config.read_replicas):
            engine_kwargs = {
                "echo": self.config.echo,
                "future": True,
                "pool_pre_ping": self.config.pool_pre_ping,
                "pool_recycle": self.config.pool_recycle,
                "poolclass": QueuePool,
                "pool_size": max(10, self.config.pool_size // 2),  # Smaller pool for reads
                "max_overflow": max(20, self.config.max_overflow // 2),
                "pool_timeout": self.config.pool_timeout,
                "connect_args": {
                    "connect_timeout": self.config.connect_timeout,
                    "command_timeout": self.config.command_timeout,
                    "server_settings": {
                        "application_name": f"MT5_Trading_System_Read_{i}",
                        "default_transaction_isolation": "read committed"
                    }
                }
            }
            
            read_engine = create_async_engine(replica_url, **engine_kwargs)
            read_session_factory = async_sessionmaker(
                read_engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,  # No auto-flush for read operations
                autocommit=False,
            )
            
            self.read_engines.append(read_engine)
            self.read_session_factories.append(read_session_factory)
            self.connection_stats['replicas'][f'replica_{i}'] = {
                'connections': 0, 'errors': 0, 'last_error': None
            }
            
            logger.info(f"Read replica {i} engine created")
    
    async def _setup_connection_monitoring(self):
        """Setup connection monitoring and health checks."""
        @event.listens_for(self.primary_engine.sync_engine, "checkout")
        def receive_checkout(dbapi_connection, connection_record, connection_proxy):
            self.connection_stats['primary']['connections'] += 1
        
        @event.listens_for(self.primary_engine.sync_engine, "invalidate")
        def receive_invalidate(dbapi_connection, connection_record, exception):
            self.connection_stats['primary']['errors'] += 1
            self.connection_stats['primary']['last_error'] = str(exception)
            logger.warning(f"Primary connection invalidated: {exception}")
    
    async def get_write_session(self) -> AsyncSession:
        """Get session for write operations (always uses primary)."""
        if not self.primary_session_factory:
            await self.initialize()
        
        return self.primary_session_factory()
    
    async def get_read_session(self) -> AsyncSession:
        """Get session for read operations (load balanced across replicas)."""
        if not self.read_session_factories:
            await self.initialize()
        
        # Round-robin load balancing for read operations
        session_factory = self.read_session_factories[self._current_read_index]
        self._current_read_index = (self._current_read_index + 1) % len(self.read_session_factories)
        
        return session_factory()
    
    async def health_check(self) -> Dict[str, Any]:
        """Comprehensive health check for all database connections."""
        health_status = {
            'primary': {'status': 'unknown', 'response_time': None, 'error': None},
            'replicas': {},
            'overall_status': 'healthy'
        }
        
        # Check primary connection
        try:
            start_time = time.time()
            async with self.get_write_session() as session:
                await session.execute(text("SELECT 1"))
            response_time = (time.time() - start_time) * 1000
            health_status['primary'] = {
                'status': 'healthy',
                'response_time': f"{response_time:.2f}ms",
                'error': None
            }
        except Exception as e:
            health_status['primary'] = {
                'status': 'unhealthy',
                'response_time': None,
                'error': str(e)
            }
            health_status['overall_status'] = 'degraded'
            logger.error(f"Primary database health check failed: {e}")
        
        # Check read replicas
        for i, _ in enumerate(self.read_session_factories):
            replica_key = f'replica_{i}'
            try:
                start_time = time.time()
                session_factory = self.read_session_factories[i]
                async with session_factory() as session:
                    await session.execute(text("SELECT 1"))
                response_time = (time.time() - start_time) * 1000
                health_status['replicas'][replica_key] = {
                    'status': 'healthy',
                    'response_time': f"{response_time:.2f}ms",
                    'error': None
                }
            except Exception as e:
                health_status['replicas'][replica_key] = {
                    'status': 'unhealthy',
                    'response_time': None,
                    'error': str(e)
                }
                logger.error(f"Read replica {i} health check failed: {e}")
        
        return health_status
    
    async def get_connection_stats(self) -> Dict[str, Any]:
        """Get detailed connection statistics."""
        stats = dict(self.connection_stats)
        
        # Add pool statistics
        if self.primary_engine:
            pool = self.primary_engine.pool
            stats['primary']['pool_stats'] = {
                'size': pool.size(),
                'checked_in': pool.checkedin(),
                'checked_out': pool.checkedout(),
                'overflow': pool.overflow(),
                'total_connections': pool.size() + pool.overflow()
            }
        
        return stats
    
    async def close_all(self):
        """Close all database connections gracefully."""
        if self.primary_engine:
            await self.primary_engine.dispose()
            logger.info("Primary database engine disposed")
        
        for i, engine in enumerate(self.read_engines):
            if engine != self.primary_engine:  # Don't dispose primary twice
                await engine.dispose()
                logger.info(f"Read replica {i} engine disposed")
        
        self.primary_engine = None
        self.read_engines = []
        self.primary_session_factory = None
        self.read_session_factories = []


# Global connection manager instance
db_manager: Optional[DatabaseConnectionManager] = None


def create_ha_database_manager() -> DatabaseConnectionManager:
    """Create high availability database manager."""
    global db_manager
    
    config = DatabaseConfig(
        primary_url=settings.get_database_url(),
        read_replicas=getattr(settings, 'DATABASE_READ_REPLICAS', None),
        pool_size=settings.DATABASE_POOL_SIZE,
        max_overflow=settings.DATABASE_MAX_OVERFLOW,
        pool_timeout=settings.DATABASE_POOL_TIMEOUT,
        pool_recycle=settings.DATABASE_POOL_RECYCLE,
        echo=settings.DATABASE_ECHO,
        connect_timeout=getattr(settings, 'DATABASE_CONNECT_TIMEOUT', 10),
        command_timeout=getattr(settings, 'DATABASE_COMMAND_TIMEOUT', 30)
    )
    
    db_manager = DatabaseConnectionManager(config)
    return db_manager


async def get_ha_write_db() -> AsyncGenerator[AsyncSession, None]:
    """
    High availability dependency function for write operations.
    Always uses primary database connection.
    """
    if db_manager is None:
        create_ha_database_manager()
        await db_manager.initialize()
    
    async with db_manager.get_write_session() as session:
        try:
            yield session
        except Exception as e:
            logger.error(f"Write database session error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_ha_read_db() -> AsyncGenerator[AsyncSession, None]:
    """
    High availability dependency function for read operations.
    Load balanced across read replicas.
    """
    if db_manager is None:
        create_ha_database_manager()
        await db_manager.initialize()
    
    async with db_manager.get_read_session() as session:
        try:
            yield session
        except Exception as e:
            logger.error(f"Read database session error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_ha_write_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for write operations with automatic transaction handling."""
    if db_manager is None:
        create_ha_database_manager()
        await db_manager.initialize()
    
    async with db_manager.get_write_session() as session:
        try:
            yield session
            await session.commit()
        except Exception as e:
            logger.error(f"Write database context error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_ha_read_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for read operations."""
    if db_manager is None:
        create_ha_database_manager()
        await db_manager.initialize()
    
    async with db_manager.get_read_session() as session:
        try:
            yield session
        except Exception as e:
            logger.error(f"Read database context error: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_ha_database():
    """Initialize high availability database connections."""
    global db_manager
    
    try:
        if db_manager is None:
            db_manager = create_ha_database_manager()
        
        await db_manager.initialize()
        
        # Test connections
        health_status = await db_manager.health_check()
        if health_status['overall_status'] != 'healthy':
            logger.warning(f"Database health check shows issues: {health_status}")
        else:
            logger.info("High availability database initialized successfully")
        
        # Create tables in development
        if settings.is_development:
            async with get_ha_write_context() as session:
                # Import all models to ensure they're registered
                from app.models import trading, market_data, risk  # noqa
                async with db_manager.primary_engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
                logger.info("Database tables created/updated")
        
    except Exception as e:
        logger.error(f"Failed to initialize high availability database: {e}")
        raise


async def close_ha_database():
    """Close high availability database connections gracefully."""
    global db_manager
    
    if db_manager:
        await db_manager.close_all()
        db_manager = None
        logger.info("High availability database connections closed")


class HADatabaseHealthCheck:
    """High availability database health check utility."""
    
    @staticmethod
    async def check_all_connections() -> Dict[str, Any]:
        """Check health of all database connections."""
        if db_manager is None:
            return {"status": "not_initialized"}
        
        return await db_manager.health_check()
    
    @staticmethod
    async def get_connection_stats() -> Dict[str, Any]:
        """Get detailed connection statistics."""
        if db_manager is None:
            return {"status": "not_initialized"}
        
        return await db_manager.get_connection_stats()
    
    @staticmethod
    async def get_performance_metrics() -> Dict[str, Any]:
        """Get performance metrics for monitoring."""
        if db_manager is None:
            return {"status": "not_initialized"}
        
        health_status = await db_manager.health_check()
        connection_stats = await db_manager.get_connection_stats()
        
        return {
            "health": health_status,
            "connections": connection_stats,
            "timestamp": time.time()
        }


# Enhanced transaction decorator for high availability
def ha_transactional(read_only: bool = False):
    """
    High availability transaction decorator.
    Uses appropriate connection based on operation type.
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            context_manager = get_ha_read_context if read_only else get_ha_write_context
            
            async with context_manager() as session:
                # Inject session into kwargs if not present
                if 'session' not in kwargs:
                    kwargs['session'] = session
                
                try:
                    result = await func(*args, **kwargs)
                    if not read_only:
                        await session.commit()
                    return result
                except Exception as e:
                    if not read_only:
                        await session.rollback()
                    logger.error(f"HA Transaction failed in {func.__name__}: {e}")
                    raise
        
        return wrapper
    return decorator


# Circuit breaker for database operations
class DatabaseCircuitBreaker:
    """Circuit breaker pattern for database operations."""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half-open
    
    async def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == "open":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "half-open"
            else:
                raise Exception("Circuit breaker is open")
        
        try:
            result = await func(*args, **kwargs)
            if self.state == "half-open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
            
            raise e


# Global circuit breaker instance
db_circuit_breaker = DatabaseCircuitBreaker()
