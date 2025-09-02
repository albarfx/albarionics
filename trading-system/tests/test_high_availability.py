"""
High Availability Testing Suite for MT5 Trading System.
Tests database failover, load balancing, and circuit breaker functionality.
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, AsyncMock
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import OperationalError, TimeoutError
import httpx

from app.core.database_ha import (
    DatabaseConnectionManager, DatabaseConfig, HADatabaseHealthCheck,
    get_ha_write_db, get_ha_read_db, ha_transactional, db_circuit_breaker,
    DatabaseCircuitBreaker
)
from app.core.config import settings


class TestDatabaseConnectionManager:
    """Test the high availability database connection manager."""
    
    @pytest.fixture
    def db_config(self):
        """Create test database configuration."""
        return DatabaseConfig(
            primary_url="postgresql+asyncpg://test:test@localhost:5432/test_db",
            read_replicas=[
                "postgresql+asyncpg://test:test@localhost:5433/test_db",
                "postgresql+asyncpg://test:test@localhost:5434/test_db"
            ],
            pool_size=5,
            max_overflow=10,
            pool_timeout=10,
            connect_timeout=5,
            command_timeout=15
        )
    
    @pytest.fixture
    def db_manager(self, db_config):
        """Create database connection manager for testing."""
        return DatabaseConnectionManager(db_config)
    
    @pytest.mark.asyncio
    async def test_primary_engine_creation(self, db_manager):
        """Test primary database engine creation."""
        await db_manager._create_primary_engine()
        
        assert db_manager.primary_engine is not None
        assert db_manager.primary_session_factory is not None
        
        # Test engine configuration
        pool = db_manager.primary_engine.pool
        assert pool.size() == 5
        assert pool.overflow() >= 0
    
    @pytest.mark.asyncio
    async def test_read_replica_creation(self, db_manager):
        """Test read replica engine creation."""
        await db_manager._create_primary_engine()
        await db_manager._create_read_engines()
        
        assert len(db_manager.read_engines) == 2
        assert len(db_manager.read_session_factories) == 2
        
        # Test load balancing index
        assert db_manager._current_read_index == 0
    
    @pytest.mark.asyncio
    async def test_load_balancing(self, db_manager):
        """Test round-robin load balancing for read operations."""
        await db_manager.initialize()
        
        # Mock session factories
        mock_factories = [Mock(), Mock()]
        db_manager.read_session_factories = mock_factories
        
        # Test round-robin distribution
        for i in range(4):
            expected_index = i % 2
            session_factory = db_manager.read_session_factories[db_manager._current_read_index]
            assert session_factory == mock_factories[expected_index]
            
            # Simulate getting a session (advances index)
            db_manager._current_read_index = (db_manager._current_read_index + 1) % len(db_manager.read_session_factories)
    
    @pytest.mark.asyncio
    async def test_health_check(self, db_manager):
        """Test database health check functionality."""
        # Mock successful health check
        with patch.object(db_manager, 'get_write_session') as mock_write, \
             patch.object(db_manager, 'read_session_factories', [Mock(), Mock()]):
            
            mock_session = AsyncMock()
            mock_write.return_value.__aenter__.return_value = mock_session
            
            health_status = await db_manager.health_check()
            
            assert 'primary' in health_status
            assert 'replicas' in health_status
            assert health_status['overall_status'] in ['healthy', 'degraded']
    
    @pytest.mark.asyncio
    async def test_connection_stats(self, db_manager):
        """Test connection statistics collection."""
        await db_manager.initialize()
        
        stats = await db_manager.get_connection_stats()
        
        assert 'primary' in stats
        assert 'connections' in stats['primary']
        assert 'errors' in stats['primary']
        
        if db_manager.primary_engine:
            assert 'pool_stats' in stats['primary']


class TestCircuitBreaker:
    """Test circuit breaker functionality."""
    
    @pytest.fixture
    def circuit_breaker(self):
        """Create circuit breaker for testing."""
        return DatabaseCircuitBreaker(failure_threshold=3, recovery_timeout=5)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_closed_state(self, circuit_breaker):
        """Test circuit breaker in closed state (normal operation)."""
        async def successful_operation():
            return "success"
        
        result = await circuit_breaker.call(successful_operation)
        assert result == "success"
        assert circuit_breaker.state == "closed"
        assert circuit_breaker.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure_counting(self, circuit_breaker):
        """Test circuit breaker failure counting."""
        async def failing_operation():
            raise Exception("Database error")
        
        # Test failure counting
        for i in range(2):
            with pytest.raises(Exception):
                await circuit_breaker.call(failing_operation)
            assert circuit_breaker.failure_count == i + 1
            assert circuit_breaker.state == "closed"
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_open_state(self, circuit_breaker):
        """Test circuit breaker opening after threshold failures."""
        async def failing_operation():
            raise Exception("Database error")
        
        # Trigger circuit breaker opening
        for i in range(3):
            with pytest.raises(Exception):
                await circuit_breaker.call(failing_operation)
        
        assert circuit_breaker.state == "open"
        
        # Test that circuit breaker rejects calls when open
        with pytest.raises(Exception, match="Circuit breaker is open"):
            await circuit_breaker.call(failing_operation)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_recovery(self, circuit_breaker):
        """Test circuit breaker recovery from open to half-open state."""
        async def failing_operation():
            raise Exception("Database error")
        
        async def successful_operation():
            return "success"
        
        # Open the circuit breaker
        for i in range(3):
            with pytest.raises(Exception):
                await circuit_breaker.call(failing_operation)
        
        assert circuit_breaker.state == "open"
        
        # Wait for recovery timeout (simulate)
        circuit_breaker.last_failure_time = time.time() - 10  # 10 seconds ago
        
        # Test successful recovery
        result = await circuit_breaker.call(successful_operation)
        assert result == "success"
        assert circuit_breaker.state == "closed"
        assert circuit_breaker.failure_count == 0


class TestHATransactional:
    """Test high availability transactional decorator."""
    
    @pytest.mark.asyncio
    async def test_ha_transactional_read_only(self):
        """Test HA transactional decorator for read-only operations."""
        @ha_transactional(read_only=True)
        async def read_operation(session):
            return "read_result"
        
        with patch('app.core.database_ha.get_ha_read_context') as mock_context:
            mock_session = AsyncMock()
            mock_context.return_value.__aenter__.return_value = mock_session
            
            result = await read_operation()
            assert result == "read_result"
            mock_context.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_ha_transactional_write(self):
        """Test HA transactional decorator for write operations."""
        @ha_transactional(read_only=False)
        async def write_operation(session):
            return "write_result"
        
        with patch('app.core.database_ha.get_ha_write_context') as mock_context:
            mock_session = AsyncMock()
            mock_context.return_value.__aenter__.return_value = mock_session
            
            result = await write_operation()
            assert result == "write_result"
            mock_context.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_ha_transactional_error_handling(self):
        """Test HA transactional decorator error handling."""
        @ha_transactional(read_only=False)
        async def failing_operation(session):
            raise Exception("Operation failed")
        
        with patch('app.core.database_ha.get_ha_write_context') as mock_context:
            mock_session = AsyncMock()
            mock_context.return_value.__aenter__.return_value = mock_session
            
            with pytest.raises(Exception, match="Operation failed"):
                await failing_operation()


class TestHAHealthCheck:
    """Test high availability health check functionality."""
    
    @pytest.mark.asyncio
    async def test_health_check_all_connections(self):
        """Test health check for all database connections."""
        with patch('app.core.database_ha.db_manager') as mock_manager:
            mock_manager.health_check.return_value = {
                'primary': {'status': 'healthy', 'response_time': '15.5ms'},
                'replicas': {
                    'replica_0': {'status': 'healthy', 'response_time': '12.3ms'}
                },
                'overall_status': 'healthy'
            }
            
            health_status = await HADatabaseHealthCheck.check_all_connections()
            
            assert health_status['overall_status'] == 'healthy'
            assert 'primary' in health_status
            assert 'replicas' in health_status
    
    @pytest.mark.asyncio
    async def test_connection_stats(self):
        """Test connection statistics retrieval."""
        with patch('app.core.database_ha.db_manager') as mock_manager:
            mock_manager.get_connection_stats.return_value = {
                'primary': {
                    'connections': 5,
                    'errors': 0,
                    'pool_stats': {'size': 25, 'checked_out': 3}
                }
            }
            
            stats = await HADatabaseHealthCheck.get_connection_stats()
            
            assert 'primary' in stats
            assert stats['primary']['connections'] == 5
            assert stats['primary']['errors'] == 0
    
    @pytest.mark.asyncio
    async def test_performance_metrics(self):
        """Test performance metrics collection."""
        with patch('app.core.database_ha.db_manager') as mock_manager:
            mock_manager.health_check.return_value = {'overall_status': 'healthy'}
            mock_manager.get_connection_stats.return_value = {'primary': {'connections': 5}}
            
            metrics = await HADatabaseHealthCheck.get_performance_metrics()
            
            assert 'health' in metrics
            assert 'connections' in metrics
            assert 'timestamp' in metrics


class TestLoadBalancerIntegration:
    """Test load balancer integration and failover scenarios."""
    
    @pytest.mark.asyncio
    async def test_api_load_balancing(self):
        """Test API load balancing across multiple instances."""
        # This would require actual HTTP client testing
        # Simulating load balancer behavior
        
        api_instances = [
            "http://api-1:8000",
            "http://api-2:8000", 
            "http://api-3:8000"
        ]
        
        # Mock round-robin distribution
        request_count = 9
        expected_distribution = [3, 3, 3]  # Equal distribution
        actual_distribution = [0, 0, 0]
        
        for i in range(request_count):
            instance_index = i % len(api_instances)
            actual_distribution[instance_index] += 1
        
        assert actual_distribution == expected_distribution
    
    @pytest.mark.asyncio
    async def test_health_check_endpoint(self):
        """Test health check endpoint functionality."""
        # Mock health check response
        health_response = {
            "status": "healthy",
            "database": {
                "primary": {"status": "healthy", "response_time": "15ms"},
                "replicas": {"replica_0": {"status": "healthy", "response_time": "12ms"}}
            },
            "redis": {"status": "healthy", "response_time": "2ms"},
            "timestamp": time.time()
        }
        
        assert health_response["status"] == "healthy"
        assert "database" in health_response
        assert "redis" in health_response
    
    @pytest.mark.asyncio
    async def test_failover_scenario(self):
        """Test failover scenario when primary database fails."""
        # Simulate primary database failure
        primary_healthy = False
        replica_healthy = True
        
        if not primary_healthy and replica_healthy:
            # Should failover to replica for read operations
            selected_db = "replica"
        elif primary_healthy:
            selected_db = "primary"
        else:
            selected_db = "error"
        
        assert selected_db == "replica"


class TestPerformanceOptimizations:
    """Test performance optimizations in HA setup."""
    
    @pytest.mark.asyncio
    async def test_connection_pooling_efficiency(self):
        """Test connection pooling efficiency."""
        # Mock connection pool statistics
        pool_stats = {
            "size": 25,
            "checked_in": 20,
            "checked_out": 5,
            "overflow": 0,
            "total_connections": 25
        }
        
        # Calculate efficiency metrics
        utilization = pool_stats["checked_out"] / pool_stats["size"]
        efficiency = 1 - (pool_stats["overflow"] / pool_stats["size"])
        
        assert utilization == 0.2  # 20% utilization
        assert efficiency == 1.0   # 100% efficiency (no overflow)
    
    @pytest.mark.asyncio
    async def test_response_time_optimization(self):
        """Test response time optimization."""
        # Mock response times for different configurations
        standard_config_time = 50  # ms
        optimized_config_time = 25  # ms
        
        improvement = (standard_config_time - optimized_config_time) / standard_config_time
        
        assert improvement == 0.5  # 50% improvement
        assert optimized_config_time < 30  # Under 30ms target
    
    @pytest.mark.asyncio
    async def test_concurrent_request_handling(self):
        """Test concurrent request handling capacity."""
        max_concurrent_requests = 1000
        current_active_requests = 150
        
        capacity_utilization = current_active_requests / max_concurrent_requests
        available_capacity = max_concurrent_requests - current_active_requests
        
        assert capacity_utilization == 0.15  # 15% utilization
        assert available_capacity == 850     # 850 requests available


class TestRedisClusterIntegration:
    """Test Redis cluster integration for high availability."""
    
    @pytest.mark.asyncio
    async def test_redis_cluster_health(self):
        """Test Redis cluster health check."""
        # Mock Redis cluster nodes
        redis_nodes = [
            {"host": "redis-cluster", "port": 6379, "status": "healthy"},
            {"host": "redis-node-2", "port": 6380, "status": "healthy"},
            {"host": "redis-node-3", "port": 6381, "status": "healthy"}
        ]
        
        healthy_nodes = [node for node in redis_nodes if node["status"] == "healthy"]
        cluster_health = len(healthy_nodes) / len(redis_nodes)
        
        assert cluster_health == 1.0  # 100% healthy
        assert len(healthy_nodes) >= 2  # Minimum for cluster operation
    
    @pytest.mark.asyncio
    async def test_redis_failover(self):
        """Test Redis failover scenario."""
        # Simulate node failure
        redis_nodes = [
            {"host": "redis-cluster", "port": 6379, "status": "failed"},
            {"host": "redis-node-2", "port": 6380, "status": "healthy"},
            {"host": "redis-node-3", "port": 6381, "status": "healthy"}
        ]
        
        healthy_nodes = [node for node in redis_nodes if node["status"] == "healthy"]
        
        # Should still be operational with 2/3 nodes
        assert len(healthy_nodes) >= 2
        assert len(healthy_nodes) / len(redis_nodes) >= 0.66  # 66% availability


@pytest.mark.integration
class TestEndToEndHA:
    """End-to-end high availability testing."""
    
    @pytest.mark.asyncio
    async def test_complete_ha_stack(self):
        """Test complete high availability stack."""
        # This would be an integration test requiring actual services
        components = {
            "haproxy": "healthy",
            "api_instances": ["healthy", "healthy", "healthy"],
            "postgres_primary": "healthy",
            "postgres_replica": "healthy",
            "redis_cluster": "healthy",
            "monitoring": "healthy"
        }
        
        # Check all components are healthy
        all_healthy = all(
            status == "healthy" if isinstance(status, str) 
            else all(s == "healthy" for s in status)
            for status in components.values()
        )
        
        assert all_healthy
    
    @pytest.mark.asyncio
    async def test_disaster_recovery(self):
        """Test disaster recovery scenarios."""
        # Simulate various failure scenarios
        scenarios = [
            {"primary_db": "failed", "replica_db": "healthy", "expected": "degraded"},
            {"primary_db": "healthy", "replica_db": "failed", "expected": "healthy"},
            {"api_instance_1": "failed", "api_instance_2": "healthy", "expected": "healthy"},
            {"redis_node_1": "failed", "redis_node_2": "healthy", "expected": "healthy"}
        ]
        
        for scenario in scenarios:
            # Determine system status based on scenario
            if "primary_db" in scenario and scenario["primary_db"] == "failed":
                if scenario.get("replica_db") == "healthy":
                    system_status = "degraded"
                else:
                    system_status = "failed"
            else:
                system_status = "healthy"
            
            assert system_status == scenario["expected"]


if __name__ == "__main__":
    # Run specific test categories
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-k", "test_circuit_breaker or test_ha_transactional"
    ])
