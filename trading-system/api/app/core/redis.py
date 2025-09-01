"""
Redis configuration and connection management for the MT5 Trading System.
Handles caching, pub/sub messaging, and session storage.
"""

import redis.asyncio as redis
from redis.asyncio import ConnectionPool
from typing import Optional, Any, Dict
import json
import logging
import time
from contextlib import asynccontextmanager

from .config import settings

logger = logging.getLogger(__name__)

# Global Redis connection pool
redis_pool: Optional[ConnectionPool] = None
redis_client: Optional[redis.Redis] = None


async def init_redis():
    """Initialize Redis connection pool and client."""
    global redis_pool, redis_client
    
    try:
        # Parse Redis URL
        redis_url = settings.REDIS_URL
        
        # Create connection pool
        redis_pool = ConnectionPool.from_url(
            redis_url,
            max_connections=settings.REDIS_POOL_SIZE,
            socket_timeout=settings.REDIS_SOCKET_TIMEOUT,
            socket_connect_timeout=settings.REDIS_SOCKET_CONNECT_TIMEOUT,
            retry_on_timeout=True,
            health_check_interval=30,
        )
        
        # Create Redis client
        redis_client = redis.Redis(
            connection_pool=redis_pool,
            decode_responses=True,  # Automatically decode responses to strings
        )
        
        # Test connection
        await redis_client.ping()
        logger.info("Redis connection established successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize Redis: {e}")
        raise


async def close_redis():
    """Close Redis connections gracefully."""
    global redis_pool, redis_client
    
    if redis_client:
        await redis_client.close()
        logger.info("Redis client closed")
    
    if redis_pool:
        await redis_pool.disconnect()
        logger.info("Redis connection pool closed")
    
    redis_client = None
    redis_pool = None


def get_redis() -> redis.Redis:
    """Get Redis client instance."""
    if redis_client is None:
        raise RuntimeError("Redis not initialized. Call init_redis() first.")
    return redis_client


def get_redis_client() -> redis.Redis:
    """Get Redis client instance (alias for compatibility)."""
    return get_redis()


@asynccontextmanager
async def get_redis_context():
    """Context manager for Redis operations."""
    client = get_redis()
    try:
        yield client
    except Exception as e:
        logger.error(f"Redis operation error: {e}")
        raise


class RedisHealthCheck:
    """Redis health check utility for monitoring."""
    
    @staticmethod
    async def check_connection() -> bool:
        """Check if Redis connection is healthy."""
        try:
            client = get_redis()
            await client.ping()
            return True
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return False
    
    @staticmethod
    async def get_connection_info() -> Dict[str, Any]:
        """Get Redis connection information for monitoring."""
        if redis_client is None:
            return {"status": "not_initialized"}
        
        try:
            client = get_redis()
            info = await client.info()
            
            return {
                "status": "connected",
                "redis_version": info.get("redis_version"),
                "connected_clients": info.get("connected_clients"),
                "used_memory": info.get("used_memory_human"),
                "total_commands_processed": info.get("total_commands_processed"),
                "keyspace_hits": info.get("keyspace_hits"),
                "keyspace_misses": info.get("keyspace_misses"),
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }


class CacheManager:
    """High-level cache management for trading data."""
    
    def __init__(self, default_ttl: int = 300):
        self.default_ttl = default_ttl
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        try:
            client = get_redis()
            value = await client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Cache get error for key {key}: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache with TTL."""
        try:
            client = get_redis()
            ttl = ttl or self.default_ttl
            serialized_value = json.dumps(value, default=str)
            await client.setex(key, ttl, serialized_value)
            return True
        except Exception as e:
            logger.error(f"Cache set error for key {key}: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        try:
            client = get_redis()
            result = await client.delete(key)
            return result > 0
        except Exception as e:
            logger.error(f"Cache delete error for key {key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        try:
            client = get_redis()
            result = await client.exists(key)
            return result > 0
        except Exception as e:
            logger.error(f"Cache exists error for key {key}: {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment counter in cache."""
        try:
            client = get_redis()
            result = await client.incrby(key, amount)
            return result
        except Exception as e:
            logger.error(f"Cache increment error for key {key}: {e}")
            return None
    
    async def expire(self, key: str, ttl: int) -> bool:
        """Set expiration time for key."""
        try:
            client = get_redis()
            result = await client.expire(key, ttl)
            return result
        except Exception as e:
            logger.error(f"Cache expire error for key {key}: {e}")
            return False


class RateLimiter:
    """Redis-based rate limiter for API protection."""
    
    def __init__(self, cache_manager: Optional[CacheManager] = None):
        self.cache = cache_manager or CacheManager()
    
    async def is_allowed(
        self, 
        key: str, 
        limit: int, 
        window: int
    ) -> bool:
        """
        Check if request is allowed based on rate limit.
        
        Args:
            key: Unique identifier for the rate limit (e.g., IP address)
            limit: Maximum number of requests allowed
            window: Time window in seconds
        
        Returns:
            True if request is allowed, False otherwise
        """
        try:
            client = get_redis()
            
            # Use sliding window rate limiting
            current_time = int(time.time())
            pipeline = client.pipeline()
            
            # Remove expired entries
            pipeline.zremrangebyscore(key, 0, current_time - window)
            
            # Count current requests
            pipeline.zcard(key)
            
            # Add current request
            pipeline.zadd(key, {str(current_time): current_time})
            
            # Set expiration
            pipeline.expire(key, window)
            
            results = await pipeline.execute()
            current_requests = results[1]
            
            return current_requests < limit
            
        except Exception as e:
            logger.error(f"Rate limiter error for key {key}: {e}")
            # Fail open - allow request if rate limiter fails
            return True


class PubSubManager:
    """Redis pub/sub manager for real-time messaging."""
    
    def __init__(self):
        self.subscribers = {}
    
    async def publish(self, channel: str, message: Dict[str, Any]) -> int:
        """Publish message to channel."""
        try:
            client = get_redis()
            serialized_message = json.dumps(message, default=str)
            result = await client.publish(channel, serialized_message)
            logger.debug(f"Published message to {channel}: {result} subscribers")
            return result
        except Exception as e:
            logger.error(f"Publish error for channel {channel}: {e}")
            return 0
    
    async def subscribe(self, channel: str, callback):
        """Subscribe to channel with callback function."""
        try:
            client = get_redis()
            pubsub = client.pubsub()
            await pubsub.subscribe(channel)
            
            self.subscribers[channel] = pubsub
            
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    try:
                        data = json.loads(message['data'])
                        await callback(channel, data)
                    except Exception as e:
                        logger.error(f"Callback error for channel {channel}: {e}")
                        
        except Exception as e:
            logger.error(f"Subscribe error for channel {channel}: {e}")
    
    async def unsubscribe(self, channel: str):
        """Unsubscribe from channel."""
        if channel in self.subscribers:
            pubsub = self.subscribers[channel]
            await pubsub.unsubscribe(channel)
            await pubsub.close()
            del self.subscribers[channel]
            logger.info(f"Unsubscribed from channel: {channel}")


# Global instances
cache_manager = CacheManager()
rate_limiter = RateLimiter(cache_manager)
pubsub_manager = PubSubManager()


# Utility functions for trading-specific caching
class TradingCache:
    """Trading-specific cache operations."""
    
    @staticmethod
    async def cache_market_data(symbol: str, data: Dict[str, Any], ttl: int = 60):
        """Cache market data for symbol."""
        key = f"market_data:{symbol}"
        await cache_manager.set(key, data, ttl)
    
    @staticmethod
    async def get_market_data(symbol: str) -> Optional[Dict[str, Any]]:
        """Get cached market data for symbol."""
        key = f"market_data:{symbol}"
        return await cache_manager.get(key)
    
    @staticmethod
    async def cache_account_info(account_id: str, data: Dict[str, Any], ttl: int = 300):
        """Cache account information."""
        key = f"account:{account_id}"
        await cache_manager.set(key, data, ttl)
    
    @staticmethod
    async def get_account_info(account_id: str) -> Optional[Dict[str, Any]]:
        """Get cached account information."""
        key = f"account:{account_id}"
        return await cache_manager.get(key)
    
    @staticmethod
    async def cache_trade_result(trade_id: str, result: Dict[str, Any], ttl: int = 3600):
        """Cache trade execution result."""
        key = f"trade_result:{trade_id}"
        await cache_manager.set(key, result, ttl)
    
    @staticmethod
    async def get_trade_result(trade_id: str) -> Optional[Dict[str, Any]]:
        """Get cached trade result."""
        key = f"trade_result:{trade_id}"
        return await cache_manager.get(key)
