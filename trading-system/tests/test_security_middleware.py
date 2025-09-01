"""
Tests for security middleware implementation.
Tests rate limiting, input validation, security headers, and authentication.
"""

import pytest
import asyncio
import json
import time
from unittest.mock import Mock, AsyncMock, patch
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
import redis.asyncio as redis

from app.core.middleware import (
    SecurityHeadersMiddleware,
    RateLimitMiddleware,
    InputValidationMiddleware,
    RequestLoggingMiddleware,
    setup_security_middleware
)
from app.core.security import RateLimiter
from app.core.config import get_settings


@pytest.fixture
def app():
    """Create a test FastAPI application."""
    app = FastAPI()
    
    @app.get("/test")
    async def test_endpoint():
        return {"message": "test"}
    
    @app.post("/test")
    async def test_post_endpoint(data: dict):
        return {"received": data}
    
    return app


@pytest.fixture
def client(app):
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
async def mock_redis():
    """Create a mock Redis client."""
    mock_redis = AsyncMock(spec=redis.Redis)
    return mock_redis


class TestSecurityHeadersMiddleware:
    """Test security headers middleware."""
    
    def test_security_headers_added(self, app, client):
        """Test that security headers are added to responses."""
        app.add_middleware(SecurityHeadersMiddleware)
        
        response = client.get("/test")
        
        assert response.status_code == 200
        
        # Check security headers
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-XSS-Protection"] == "1; mode=block"
        assert "max-age=31536000" in response.headers["Strict-Transport-Security"]
        assert "default-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert response.headers["Server"] == "MT5-Trading-System"
        assert response.headers["X-API-Version"] == "v1"
    
    def test_processing_time_header(self, app, client):
        """Test that processing time header is added."""
        app.add_middleware(SecurityHeadersMiddleware)
        
        response = client.get("/test")
        
        assert "X-Processing-Time" in response.headers
        processing_time = response.headers["X-Processing-Time"]
        assert processing_time.endswith("s")
        assert float(processing_time[:-1]) >= 0


class TestRateLimitMiddleware:
    """Test rate limiting middleware."""
    
    @pytest.mark.asyncio
    async def test_rate_limiting_allowed(self, app, mock_redis):
        """Test that requests within rate limit are allowed."""
        # Mock rate limiter to allow requests
        with patch('app.core.middleware.RateLimiter') as mock_rate_limiter_class:
            mock_rate_limiter = AsyncMock()
            mock_rate_limiter.is_allowed.return_value = (True, 99, 60)
            mock_rate_limiter_class.return_value = mock_rate_limiter
            
            app.add_middleware(RateLimitMiddleware, redis_client=mock_redis)
            client = TestClient(app)
            
            response = client.get("/test")
            
            assert response.status_code == 200
            assert response.headers["X-RateLimit-Limit"] == "200"  # Default limit
            assert response.headers["X-RateLimit-Remaining"] == "99"
            assert "X-RateLimit-Reset" in response.headers
    
    @pytest.mark.asyncio
    async def test_rate_limiting_exceeded(self, app, mock_redis):
        """Test that requests exceeding rate limit are blocked."""
        # Mock rate limiter to block requests
        with patch('app.core.middleware.RateLimiter') as mock_rate_limiter_class:
            mock_rate_limiter = AsyncMock()
            mock_rate_limiter.is_allowed.return_value = (False, 0, 60)
            mock_rate_limiter_class.return_value = mock_rate_limiter
            
            app.add_middleware(RateLimitMiddleware, redis_client=mock_redis)
            client = TestClient(app)
            
            response = client.get("/test")
            
            assert response.status_code == 429
            assert "Rate limit exceeded" in response.json()["error"]
            assert response.headers["X-RateLimit-Limit"] == "200"
            assert response.headers["X-RateLimit-Remaining"] == "0"
            assert response.headers["Retry-After"] == "60"
    
    def test_whitelisted_ip_bypass(self, app, mock_redis):
        """Test that whitelisted IPs bypass rate limiting."""
        app.add_middleware(RateLimitMiddleware, redis_client=mock_redis)
        
        # Mock request with localhost IP (whitelisted)
        with patch('app.core.middleware.RateLimitMiddleware._get_client_ip') as mock_get_ip:
            mock_get_ip.return_value = "127.0.0.1"
            
            client = TestClient(app)
            response = client.get("/test")
            
            assert response.status_code == 200
    
    def test_no_redis_fallback(self, app):
        """Test that middleware works without Redis."""
        app.add_middleware(RateLimitMiddleware, redis_client=None)
        client = TestClient(app)
        
        response = client.get("/test")
        
        assert response.status_code == 200


class TestInputValidationMiddleware:
    """Test input validation middleware."""
    
    def test_valid_query_params(self, app, client):
        """Test that valid query parameters are allowed."""
        app.add_middleware(InputValidationMiddleware)
        
        response = client.get("/test?param=value&number=123")
        
        assert response.status_code == 200
    
    def test_suspicious_query_params(self, app, client):
        """Test that suspicious query parameters are blocked."""
        app.add_middleware(InputValidationMiddleware)
        
        # SQL injection attempt
        response = client.get("/test?param='; DROP TABLE users; --")
        
        assert response.status_code == 400
        assert "Invalid input" in response.json()["error"]
    
    def test_valid_json_body(self, app, client):
        """Test that valid JSON body is allowed."""
        app.add_middleware(InputValidationMiddleware)
        
        response = client.post("/test", json={"name": "test", "value": 123})
        
        assert response.status_code == 200
    
    def test_suspicious_json_body(self, app, client):
        """Test that suspicious JSON body is blocked."""
        app.add_middleware(InputValidationMiddleware)
        
        # XSS attempt
        response = client.post("/test", json={"name": "<script>alert('xss')</script>"})
        
        assert response.status_code == 400
        assert "Invalid input" in response.json()["error"]
    
    def test_request_size_limit(self, app, client):
        """Test that large requests are blocked."""
        app.add_middleware(InputValidationMiddleware)
        
        # Create a large payload (larger than 10MB limit)
        large_data = "x" * (11 * 1024 * 1024)  # 11MB
        
        response = client.post(
            "/test",
            data=large_data,
            headers={"content-type": "text/plain", "content-length": str(len(large_data))}
        )
        
        assert response.status_code == 413
        assert "Request too large" in response.json()["error"]
    
    def test_skip_validation_paths(self, app, client):
        """Test that certain paths skip validation."""
        app.add_middleware(InputValidationMiddleware)
        
        # Add docs endpoint
        @app.get("/docs")
        async def docs():
            return {"docs": "swagger"}
        
        # This should not be validated even with suspicious content
        response = client.get("/docs?param=<script>alert('test')</script>")
        
        assert response.status_code == 200


class TestRequestLoggingMiddleware:
    """Test request logging middleware."""
    
    def test_request_logging(self, app, client):
        """Test that requests are logged."""
        with patch('app.core.middleware.logger') as mock_logger:
            app.add_middleware(RequestLoggingMiddleware)
            
            response = client.get("/test")
            
            assert response.status_code == 200
            assert "X-Request-ID" in response.headers
            
            # Check that logging was called
            assert mock_logger.info.called
            
            # Check log calls
            log_calls = [call.args[0] for call in mock_logger.info.call_args_list]
            assert any("Incoming request" in call for call in log_calls)
            assert any("Request completed successfully" in call for call in log_calls)
    
    def test_error_logging(self, app, client):
        """Test that errors are logged."""
        # Add an endpoint that raises an exception
        @app.get("/error")
        async def error_endpoint():
            raise Exception("Test error")
        
        with patch('app.core.middleware.logger') as mock_logger:
            app.add_middleware(RequestLoggingMiddleware)
            
            response = client.get("/error")
            
            assert response.status_code == 500
            assert mock_logger.error.called


class TestSecurityMiddlewareIntegration:
    """Test complete security middleware integration."""
    
    def test_middleware_order(self, app, client):
        """Test that middleware is applied in correct order."""
        setup_security_middleware(app, None)
        
        response = client.get("/test")
        
        assert response.status_code == 200
        
        # Check that all security features are present
        assert "X-Frame-Options" in response.headers  # Security headers
        assert "X-Request-ID" in response.headers     # Request logging
        assert "Access-Control-Allow-Origin" in response.headers  # CORS
    
    def test_authentication_endpoints_rate_limiting(self, app):
        """Test that authentication endpoints have stricter rate limits."""
        # Add auth endpoint
        @app.post("/api/v1/auth/login")
        async def login():
            return {"token": "test"}
        
        with patch('app.core.middleware.RateLimiter') as mock_rate_limiter_class:
            mock_rate_limiter = AsyncMock()
            mock_rate_limiter.is_allowed.return_value = (True, 4, 300)
            mock_rate_limiter_class.return_value = mock_rate_limiter
            
            app.add_middleware(RateLimitMiddleware, redis_client=AsyncMock())
            client = TestClient(app)
            
            response = client.post("/api/v1/auth/login")
            
            assert response.status_code == 200
            # Should use auth-specific rate limit (5 requests per 5 minutes)
            mock_rate_limiter.is_allowed.assert_called_once()
            call_args = mock_rate_limiter.is_allowed.call_args
            assert call_args[1]['limit'] == 5
            assert call_args[1]['window'] == 300
    
    def test_cors_configuration(self, app, client):
        """Test CORS configuration."""
        setup_security_middleware(app, None)
        
        # Test preflight request
        response = client.options(
            "/test",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET"
            }
        )
        
        assert response.status_code == 200
        assert "Access-Control-Allow-Origin" in response.headers
        assert "Access-Control-Allow-Methods" in response.headers
    
    def test_comprehensive_security_response(self, app, client):
        """Test that all security measures work together."""
        setup_security_middleware(app, None)
        
        response = client.get("/test")
        
        assert response.status_code == 200
        
        # Security headers
        security_headers = [
            "X-Frame-Options",
            "X-Content-Type-Options", 
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy",
            "Referrer-Policy",
            "Permissions-Policy"
        ]
        
        for header in security_headers:
            assert header in response.headers
        
        # Request tracking
        assert "X-Request-ID" in response.headers
        assert "X-Processing-Time" in response.headers
        
        # CORS
        assert "Access-Control-Allow-Origin" in response.headers


class TestRateLimiterClass:
    """Test the RateLimiter class directly."""
    
    @pytest.mark.asyncio
    async def test_rate_limiter_allow(self):
        """Test rate limiter allows requests within limit."""
        mock_redis = AsyncMock()
        mock_redis.get.return_value = None  # No existing count
        mock_redis.incr.return_value = 1
        mock_redis.expire.return_value = True
        
        rate_limiter = RateLimiter(mock_redis)
        
        allowed, remaining, reset_time = await rate_limiter.is_allowed(
            key="test_key",
            limit=10,
            window=60
        )
        
        assert allowed is True
        assert remaining == 9
        assert reset_time > 0
    
    @pytest.mark.asyncio
    async def test_rate_limiter_block(self):
        """Test rate limiter blocks requests over limit."""
        mock_redis = AsyncMock()
        mock_redis.get.return_value = b"10"  # At limit
        mock_redis.incr.return_value = 11
        
        rate_limiter = RateLimiter(mock_redis)
        
        allowed, remaining, reset_time = await rate_limiter.is_allowed(
            key="test_key",
            limit=10,
            window=60
        )
        
        assert allowed is False
        assert remaining == 0
        assert reset_time > 0
    
    @pytest.mark.asyncio
    async def test_rate_limiter_redis_error(self):
        """Test rate limiter handles Redis errors gracefully."""
        mock_redis = AsyncMock()
        mock_redis.get.side_effect = Exception("Redis error")
        
        rate_limiter = RateLimiter(mock_redis)
        
        allowed, remaining, reset_time = await rate_limiter.is_allowed(
            key="test_key",
            limit=10,
            window=60
        )
        
        # Should allow request if Redis fails
        assert allowed is True
        assert remaining == 10
        assert reset_time > 0


@pytest.mark.integration
class TestSecurityMiddlewareIntegrationWithAuth:
    """Integration tests with authentication system."""
    
    def test_auth_endpoints_integration(self, app, client):
        """Test that auth endpoints work with security middleware."""
        # Add auth service mock
        from app.services.auth_service import AuthService
        
        with patch.object(AuthService, 'login') as mock_login:
            mock_login.return_value = {
                "access_token": "test_token",
                "token_type": "bearer"
            }
            
            setup_security_middleware(app, None)
            
            # Add auth endpoint
            @app.post("/api/v1/auth/login")
            async def login(credentials: dict):
                return await AuthService.login(credentials)
            
            response = client.post(
                "/api/v1/auth/login",
                json={"email": "test@example.com", "password": "password123"}
            )
            
            assert response.status_code == 200
            assert "access_token" in response.json()
            
            # Check security headers are present
            assert "X-Frame-Options" in response.headers
            assert "X-Request-ID" in response.headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
