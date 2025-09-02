"""
Security middleware for the MT5 Trading System API.
Implements rate limiting, input validation, security headers, and CORS configuration.
"""

import time
import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from ipaddress import ip_address, ip_network

from fastapi import Request, Response, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import RateLimiter
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers to all responses.
    Implements OWASP security header recommendations.
    """
    
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.security_headers = {
            # Prevent clickjacking attacks
            "X-Frame-Options": "DENY",
            # Prevent MIME type sniffing
            "X-Content-Type-Options": "nosniff",
            # Enable XSS protection
            "X-XSS-Protection": "1; mode=block",
            # Enforce HTTPS
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
            # Content Security Policy
            "Content-Security-Policy": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "frame-ancestors 'none'"
            ),
            # Referrer Policy
            "Referrer-Policy": "strict-origin-when-cross-origin",
            # Permissions Policy
            "Permissions-Policy": (
                "geolocation=(), "
                "microphone=(), "
                "camera=(), "
                "payment=(), "
                "usb=(), "
                "magnetometer=(), "
                "gyroscope=(), "
                "speaker=()"
            ),
            # Server identification
            "Server": "MT5-Trading-System",
            # API version
            "X-API-Version": "v1"
        }
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Add security headers to response."""
        try:
            response = await call_next(request)
            
            # Add security headers
            for header, value in self.security_headers.items():
                response.headers[header] = value
            
            # Add request ID for tracing
            if hasattr(request.state, 'request_id'):
                response.headers["X-Request-ID"] = request.state.request_id
            
            # Add processing time
            if hasattr(request.state, 'start_time'):
                processing_time = time.time() - request.state.start_time
                response.headers["X-Processing-Time"] = f"{processing_time:.3f}s"
            
            return response
            
        except Exception as e:
            logger.error(f"Security headers middleware error: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"error": "Internal server error", "detail": "Security middleware failed"}
            )


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Advanced rate limiting middleware with multiple strategies.
    Implements sliding window rate limiting with Redis backend.
    """
    
    def __init__(self, app, redis_client: Optional[redis.Redis] = None, **kwargs):
        super().__init__(app)
        self.redis_client = redis_client
        self.rate_limiter = RateLimiter(redis_client) if redis_client else None
        
        # Rate limiting rules (requests per window)
        self.rate_limits = {
            # Authentication endpoints - stricter limits
            "/auth/login": {"requests": 5, "window": 300},  # 5 requests per 5 minutes
            "/auth/register": {"requests": 3, "window": 3600},  # 3 requests per hour
            "/auth/reset-password": {"requests": 3, "window": 3600},  # 3 requests per hour
            
            # Trading endpoints - moderate limits
            "/trading": {"requests": 100, "window": 60},  # 100 requests per minute
            "/accounts": {"requests": 50, "window": 60},  # 50 requests per minute
            
            # Market data - higher limits for real-time data
            "/market-data": {"requests": 1000, "window": 60},  # 1000 requests per minute
            "/ws": {"requests": 10, "window": 60},  # 10 WebSocket connections per minute
            
            # Analytics endpoints - moderate limits
            "/risk": {"requests": 50, "window": 60},
            "/advanced-risk": {"requests": 20, "window": 60},
            "/performance": {"requests": 30, "window": 60},
            "/strategy": {"requests": 50, "window": 60},
            "/notifications": {"requests": 100, "window": 60},
            
            # Default rate limit
            "default": {"requests": 200, "window": 60}  # 200 requests per minute
        }
        
        # IP whitelist for internal services
        self.ip_whitelist = [
            ip_network("127.0.0.0/8"),  # Localhost
            ip_network("10.0.0.0/8"),   # Private network
            ip_network("172.16.0.0/12"), # Private network
            ip_network("192.168.0.0/16") # Private network
        ]
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        # Check for forwarded headers (load balancer/proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct connection
        return request.client.host if request.client else "unknown"
    
    def _is_whitelisted_ip(self, ip_str: str) -> bool:
        """Check if IP is in whitelist."""
        try:
            client_ip = ip_address(ip_str)
            return any(client_ip in network for network in self.ip_whitelist)
        except ValueError:
            return False
    
    def _get_rate_limit_key(self, request: Request) -> tuple[str, Dict[str, Any]]:
        """Get rate limit key and configuration for request."""
        path = request.url.path
        
        # Find matching rate limit rule
        for pattern, config in self.rate_limits.items():
            if pattern == "default":
                continue
            if path.startswith(f"/api/v1{pattern}"):
                return f"rate_limit:{pattern}:{self._get_client_ip(request)}", config
        
        # Use default rate limit
        return f"rate_limit:default:{self._get_client_ip(request)}", self.rate_limits["default"]
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Apply rate limiting to request."""
        try:
            client_ip = self._get_client_ip(request)
            
            # Skip rate limiting for whitelisted IPs
            if self._is_whitelisted_ip(client_ip):
                return await call_next(request)
            
            # Skip rate limiting if Redis is not available
            if not self.rate_limiter:
                logger.warning("Rate limiting disabled - Redis not available")
                return await call_next(request)
            
            # Get rate limit configuration
            rate_key, config = self._get_rate_limit_key(request)
            
            # Check rate limit
            is_allowed, remaining, reset_time = await self.rate_limiter.is_allowed(
                key=rate_key,
                limit=config["requests"],
                window=config["window"]
            )
            
            if not is_allowed:
                # Rate limit exceeded
                logger.warning(
                    f"Rate limit exceeded for {client_ip} on {request.url.path}",
                    extra={
                        "client_ip": client_ip,
                        "path": request.url.path,
                        "rate_key": rate_key,
                        "limit": config["requests"],
                        "window": config["window"]
                    }
                )
                
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": "Rate limit exceeded",
                        "detail": f"Too many requests. Limit: {config['requests']} per {config['window']} seconds",
                        "retry_after": reset_time
                    },
                    headers={
                        "X-RateLimit-Limit": str(config["requests"]),
                        "X-RateLimit-Remaining": str(remaining),
                        "X-RateLimit-Reset": str(reset_time),
                        "Retry-After": str(reset_time)
                    }
                )
            
            # Process request
            response = await call_next(request)
            
            # Add rate limit headers to response
            response.headers["X-RateLimit-Limit"] = str(config["requests"])
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_time)
            
            return response
            
        except Exception as e:
            logger.error(f"Rate limit middleware error: {str(e)}")
            # Continue processing if rate limiting fails
            return await call_next(request)


class InputValidationMiddleware(BaseHTTPMiddleware):
    """
    Input validation and sanitization middleware.
    Protects against common injection attacks and malicious input.
    """
    
    def __init__(self, app, **kwargs):
        super().__init__(app)
        
        # Suspicious patterns to detect
        self.suspicious_patterns = [
            # SQL injection patterns
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|UNION)\b)",
            r"(--|#|/\*|\*/)",
            r"(\b(OR|AND)\s+\d+\s*=\s*\d+)",
            
            # XSS patterns
            r"(<script[^>]*>.*?</script>)",
            r"(javascript:|vbscript:|onload=|onerror=)",
            r"(<iframe|<object|<embed|<applet)",
            
            # Command injection patterns
            r"(;|\||&|`|\$\(|\${)",
            r"(\b(rm|cat|ls|ps|kill|chmod|sudo)\b)",
            
            # Path traversal patterns
            r"(\.\./|\.\.\\)",
            r"(/etc/passwd|/etc/shadow|/proc/)",
            
            # LDAP injection patterns
            r"(\*|\(|\)|&|\|)",
            
            # NoSQL injection patterns
            r"(\$where|\$ne|\$gt|\$lt|\$regex)"
        ]
        
        # Compile patterns for performance
        import re
        self.compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.suspicious_patterns]
        
        # Maximum request size (10MB)
        self.max_request_size = 10 * 1024 * 1024
        
        # Paths to skip validation (e.g., file uploads)
        self.skip_validation_paths = [
            "/docs",
            "/redoc",
            "/openapi.json"
        ]
    
    def _sanitize_string(self, value: str) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            return value
        
        # Remove null bytes
        value = value.replace('\x00', '')
        
        # Normalize unicode
        import unicodedata
        value = unicodedata.normalize('NFKC', value)
        
        # Limit length
        if len(value) > 10000:  # 10KB limit for string fields
            value = value[:10000]
        
        return value
    
    def _is_suspicious_input(self, value: str) -> bool:
        """Check if input contains suspicious patterns."""
        if not isinstance(value, str):
            return False
        
        for pattern in self.compiled_patterns:
            if pattern.search(value):
                return True
        
        return False
    
    def _validate_json_data(self, data: Any, path: str = "") -> tuple[bool, str]:
        """Recursively validate JSON data."""
        if isinstance(data, dict):
            for key, value in data.items():
                # Validate key
                if self._is_suspicious_input(str(key)):
                    return False, f"Suspicious key detected: {path}.{key}"
                
                # Recursively validate value
                is_valid, error = self._validate_json_data(value, f"{path}.{key}")
                if not is_valid:
                    return False, error
        
        elif isinstance(data, list):
            for i, item in enumerate(data):
                is_valid, error = self._validate_json_data(item, f"{path}[{i}]")
                if not is_valid:
                    return False, error
        
        elif isinstance(data, str):
            if self._is_suspicious_input(data):
                return False, f"Suspicious input detected: {path}"
        
        return True, ""
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Validate and sanitize request input."""
        try:
            # Skip validation for certain paths
            if any(request.url.path.startswith(path) for path in self.skip_validation_paths):
                return await call_next(request)
            
            # Check request size
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > self.max_request_size:
                logger.warning(f"Request too large: {content_length} bytes from {request.client.host}")
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"error": "Request too large", "detail": "Request exceeds maximum size limit"}
                )
            
            # Validate query parameters
            for key, value in request.query_params.items():
                if self._is_suspicious_input(key) or self._is_suspicious_input(value):
                    logger.warning(
                        f"Suspicious query parameter detected: {key}={value} from {request.client.host}",
                        extra={"client_ip": request.client.host, "suspicious_param": f"{key}={value}"}
                    )
                    return JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"error": "Invalid input", "detail": "Suspicious query parameter detected"}
                    )
            
            # Validate JSON body for POST/PUT/PATCH requests
            if request.method in ["POST", "PUT", "PATCH"]:
                content_type = request.headers.get("content-type", "")
                if "application/json" in content_type:
                    try:
                        # Read and parse JSON body
                        body = await request.body()
                        if body:
                            json_data = json.loads(body)
                            
                            # Validate JSON data
                            is_valid, error = self._validate_json_data(json_data)
                            if not is_valid:
                                logger.warning(
                                    f"Suspicious JSON input detected: {error} from {request.client.host}",
                                    extra={"client_ip": request.client.host, "validation_error": error}
                                )
                                return JSONResponse(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    content={"error": "Invalid input", "detail": "Suspicious input detected in request body"}
                                )
                            
                            # Create new request with sanitized body
                            # Note: FastAPI will re-parse the body, so we don't modify it here
                    
                    except json.JSONDecodeError:
                        # Let FastAPI handle JSON parsing errors
                        pass
                    except Exception as e:
                        logger.error(f"Input validation error: {str(e)}")
            
            # Process request
            response = await call_next(request)
            return response
            
        except Exception as e:
            logger.error(f"Input validation middleware error: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"error": "Internal server error", "detail": "Input validation failed"}
            )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Request logging middleware for security monitoring and audit trails.
    """
    
    def __init__(self, app, **kwargs):
        super().__init__(app)
        
        # Sensitive paths that should be logged with extra detail
        self.sensitive_paths = [
            "/auth",
            "/trading",
            "/accounts"
        ]
        
        # Headers to exclude from logging (sensitive information)
        self.excluded_headers = {
            "authorization",
            "cookie",
            "x-api-key",
            "x-auth-token"
        }
    
    def _get_client_info(self, request: Request) -> Dict[str, Any]:
        """Extract client information from request."""
        return {
            "ip": request.client.host if request.client else "unknown",
            "user_agent": request.headers.get("user-agent", "unknown"),
            "referer": request.headers.get("referer"),
            "forwarded_for": request.headers.get("x-forwarded-for"),
            "real_ip": request.headers.get("x-real-ip")
        }
    
    def _should_log_detailed(self, request: Request) -> bool:
        """Check if request should be logged with detailed information."""
        return any(request.url.path.startswith(f"/api/v1{path}") for path in self.sensitive_paths)
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Log request and response for security monitoring."""
        start_time = time.time()
        request.state.start_time = start_time
        
        # Generate request ID for tracing
        import uuid
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        try:
            # Log incoming request
            client_info = self._get_client_info(request)
            
            log_data = {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query_params": dict(request.query_params),
                "client_info": client_info,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Add detailed logging for sensitive endpoints
            if self._should_log_detailed(request):
                # Log headers (excluding sensitive ones)
                headers = {
                    k: v for k, v in request.headers.items()
                    if k.lower() not in self.excluded_headers
                }
                log_data["headers"] = headers
                log_data["content_type"] = request.headers.get("content-type")
                log_data["content_length"] = request.headers.get("content-length")
            
            logger.info("Incoming request", extra=log_data)
            
            # Process request
            response = await call_next(request)
            
            # Log response
            processing_time = time.time() - start_time
            
            response_log_data = {
                "request_id": request_id,
                "status_code": response.status_code,
                "processing_time": f"{processing_time:.3f}s",
                "response_size": response.headers.get("content-length"),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Log level based on status code
            if response.status_code >= 500:
                logger.error("Request completed with server error", extra=response_log_data)
            elif response.status_code >= 400:
                logger.warning("Request completed with client error", extra=response_log_data)
            else:
                logger.info("Request completed successfully", extra=response_log_data)
            
            return response
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(
                f"Request processing failed: {str(e)}",
                extra={
                    "request_id": request_id,
                    "processing_time": f"{processing_time:.3f}s",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"error": "Internal server error", "request_id": request_id}
            )


def setup_cors_middleware(app):
    """
    Configure CORS middleware with secure defaults.
    """
    # CORS configuration
    allowed_origins = [
        "http://localhost:3000",  # React development server
        "http://localhost:8080",  # Vue development server
        "https://localhost:3000", # HTTPS development
        "https://localhost:8080", # HTTPS development
    ]
    
    # Add production origins from environment
    if settings.ALLOWED_ORIGINS:
        allowed_origins.extend(settings.ALLOWED_ORIGINS.split(","))
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Accept-Language",
            "Content-Language",
            "Content-Type",
            "Authorization",
            "X-API-Key",
            "X-Request-ID",
            "X-Forwarded-For",
            "X-Real-IP"
        ],
        expose_headers=[
            "X-Request-ID",
            "X-Processing-Time",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset"
        ]
    )


def setup_security_middleware(app, redis_client: Optional[redis.Redis] = None):
    """
    Setup all security middleware in the correct order.
    """
    # 1. Request logging (first to capture all requests)
    app.add_middleware(RequestLoggingMiddleware)
    
    # 2. Security headers (early to ensure all responses have security headers)
    app.add_middleware(SecurityHeadersMiddleware)
    
    # 3. Input validation (TEMPORARILY DISABLED - CAUSES POST TIMEOUT)
    # app.add_middleware(InputValidationMiddleware)  # <-- DISABLED TO FIX POST ENDPOINTS
    
    # 4. Rate limiting (after validation, before business logic)
    app.add_middleware(RateLimitMiddleware, redis_client=redis_client)
    
    # 5. CORS (last middleware to be applied first)
    setup_cors_middleware(app)
    
    logger.info("Security middleware configured successfully")
