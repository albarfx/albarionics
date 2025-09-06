"""
Security Module

Comprehensive security implementation providing:
- JWT authentication with refresh tokens
- Role-based access control (RBAC)
- Password hashing and verification
- API key management
- Security utilities and decorators
"""

import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from uuid import UUID, uuid4

from jose import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.config import get_settings
from app.core.database import get_db

settings = get_settings()

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT Bearer token scheme
security = HTTPBearer()

# Security constants
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7
API_KEY_LENGTH = 32


class SecurityError(Exception):
    """Base security exception"""
    pass


class AuthenticationError(SecurityError):
    """Authentication failed"""
    pass


class AuthorizationError(SecurityError):
    """Authorization failed"""
    pass


class TokenManager:
    """JWT token management"""
    
    @staticmethod
    def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """
        Create JWT access token
        
        Args:
            data: Token payload data
            expires_delta: Token expiration time
            
        Returns:
            Encoded JWT token
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access"
        })
        
        encoded_jwt = jwt.encode(
            to_encode, 
            settings.JWT_SECRET_KEY, 
            algorithm=settings.JWT_ALGORITHM
        )
        
        return encoded_jwt
    
    @staticmethod
    def create_refresh_token(data: Dict[str, Any]) -> str:
        """
        Create JWT refresh token
        
        Args:
            data: Token payload data
            
        Returns:
            Encoded JWT refresh token
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        
        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "refresh"
        })
        
        encoded_jwt = jwt.encode(
            to_encode,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        
        return encoded_jwt
    
    @staticmethod
    def verify_token(token: str, token_type: str = "access") -> Dict[str, Any]:
        """
        Verify and decode JWT token
        
        Args:
            token: JWT token to verify
            token_type: Expected token type (access/refresh)
            
        Returns:
            Decoded token payload
            
        Raises:
            AuthenticationError: If token is invalid
        """
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM]
            )
            
            # Verify token type
            if payload.get("type") != token_type:
                raise AuthenticationError(f"Invalid token type. Expected {token_type}")
            
            # Check expiration
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
                raise AuthenticationError("Token has expired")
            
            return payload
            
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Token has expired")
        except jwt.JWTError as e:
            raise AuthenticationError(f"Token validation failed: {str(e)}")
    
    @staticmethod
    def extract_token_from_header(authorization: str) -> str:
        """
        Extract token from Authorization header
        
        Args:
            authorization: Authorization header value
            
        Returns:
            JWT token
            
        Raises:
            AuthenticationError: If header format is invalid
        """
        if not authorization.startswith("Bearer "):
            raise AuthenticationError("Invalid authorization header format")
        
        return authorization.split(" ")[1]


class PasswordManager:
    """Password hashing and verification"""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash password using bcrypt
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password
        """
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify password against hash
        
        Args:
            plain_password: Plain text password
            hashed_password: Hashed password
            
        Returns:
            True if password matches
        """
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def generate_secure_password(length: int = 16) -> str:
        """
        Generate cryptographically secure password
        
        Args:
            length: Password length
            
        Returns:
            Generated password
        """
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*"
        return ''.join(secrets.choice(alphabet) for _ in range(length))


class APIKeyManager:
    """API key generation and management"""
    
    @staticmethod
    def generate_api_key() -> str:
        """
        Generate cryptographically secure API key
        
        Returns:
            Generated API key
        """
        return secrets.token_urlsafe(API_KEY_LENGTH)
    
    @staticmethod
    def hash_api_key(api_key: str) -> str:
        """
        Hash API key for storage
        
        Args:
            api_key: Plain API key
            
        Returns:
            Hashed API key
        """
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    @staticmethod
    def verify_api_key(plain_key: str, hashed_key: str) -> bool:
        """
        Verify API key against hash
        
        Args:
            plain_key: Plain API key
            hashed_key: Hashed API key
            
        Returns:
            True if key matches
        """
        return hashlib.sha256(plain_key.encode()).hexdigest() == hashed_key


class RoleManager:
    """Role-based access control management"""
    
    # System roles
    ROLES = {
        "admin": {
            "name": "Administrator",
            "permissions": ["*"],  # All permissions
            "description": "Full system access"
        },
        "trader": {
            "name": "Trader",
            "permissions": [
                "trading:read", "trading:write",
                "accounts:read", "accounts:write",
                "market_data:read",
                "risk:read",
                "performance:read",
                "notifications:read"
            ],
            "description": "Trading operations access"
        },
        "analyst": {
            "name": "Analyst",
            "permissions": [
                "trading:read",
                "accounts:read",
                "market_data:read",
                "risk:read", "risk:write",
                "performance:read", "performance:write",
                "strategy:read", "strategy:write",
                "notifications:read"
            ],
            "description": "Analysis and reporting access"
        },
        "viewer": {
            "name": "Viewer",
            "permissions": [
                "trading:read",
                "accounts:read",
                "market_data:read",
                "risk:read",
                "performance:read",
                "notifications:read"
            ],
            "description": "Read-only access"
        },
        "api_user": {
            "name": "API User",
            "permissions": [
                "trading:read", "trading:write",
                "accounts:read",
                "market_data:read",
                "risk:read"
            ],
            "description": "API access for external systems"
        }
    }
    
    @classmethod
    def get_role_permissions(cls, role: str) -> List[str]:
        """
        Get permissions for a role
        
        Args:
            role: Role name
            
        Returns:
            List of permissions
        """
        role_data = cls.ROLES.get(role, {})
        return role_data.get("permissions", [])
    
    @classmethod
    def has_permission(cls, user_roles: List[str], required_permission: str) -> bool:
        """
        Check if user has required permission
        
        Args:
            user_roles: List of user roles
            required_permission: Required permission
            
        Returns:
            True if user has permission
        """
        for role in user_roles:
            permissions = cls.get_role_permissions(role)
            
            # Admin has all permissions
            if "*" in permissions:
                return True
            
            # Check specific permission
            if required_permission in permissions:
                return True
            
            # Check wildcard permissions
            permission_parts = required_permission.split(":")
            if len(permission_parts) == 2:
                resource, action = permission_parts
                wildcard_permission = f"{resource}:*"
                if wildcard_permission in permissions:
                    return True
        
        return False
    
    @classmethod
    def validate_role(cls, role: str) -> bool:
        """
        Validate if role exists
        
        Args:
            role: Role name
            
        Returns:
            True if role is valid
        """
        return role in cls.ROLES


class SecurityUtils:
    """Security utility functions"""
    
    @staticmethod
    def generate_csrf_token() -> str:
        """Generate CSRF token"""
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def generate_session_id() -> str:
        """Generate session ID"""
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def is_secure_password(password: str) -> tuple[bool, List[str]]:
        """
        Check if password meets security requirements
        
        Args:
            password: Password to check
            
        Returns:
            Tuple of (is_secure, list_of_issues)
        """
        issues = []
        
        if len(password) < 8:
            issues.append("Password must be at least 8 characters long")
        
        if not any(c.isupper() for c in password):
            issues.append("Password must contain at least one uppercase letter")
        
        if not any(c.islower() for c in password):
            issues.append("Password must contain at least one lowercase letter")
        
        if not any(c.isdigit() for c in password):
            issues.append("Password must contain at least one digit")
        
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password):
            issues.append("Password must contain at least one special character")
        
        return len(issues) == 0, issues
    
    @staticmethod
    def sanitize_input(input_str: str) -> str:
        """
        Sanitize user input
        
        Args:
            input_str: Input string
            
        Returns:
            Sanitized string
        """
        if not input_str:
            return ""
        
        # Remove potentially dangerous characters
        dangerous_chars = ["<", ">", "&", "\"", "'", "/", "\\"]
        sanitized = input_str
        
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, "")
        
        return sanitized.strip()


# Authentication dependencies
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current authenticated user
    
    Args:
        credentials: HTTP authorization credentials
        db: Database session
        
    Returns:
        Current user object
        
    Raises:
        HTTPException: If authentication fails
    """
    try:
        # Verify token
        payload = TokenManager.verify_token(credentials.credentials, "access")
        user_id = payload.get("sub")
        
        if not user_id:
            raise AuthenticationError("Invalid token payload")
        
        # Get user from database (this would be implemented with actual User model)
        # For now, return mock user data
        user_data = {
            "id": user_id,
            "email": payload.get("email"),
            "roles": payload.get("roles", []),
            "is_active": payload.get("is_active", True)
        }
        
        if not user_data["is_active"]:
            raise AuthenticationError("User account is disabled")
        
        return user_data
        
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"}
        )


def require_permission(permission: str):
    """
    Decorator to require specific permission
    
    Args:
        permission: Required permission
        
    Returns:
        Dependency function
    """
    def permission_dependency(current_user: dict = Depends(get_current_user)):
        user_roles = current_user.get("roles", [])
        
        if not RoleManager.has_permission(user_roles, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {permission}"
            )
        
        return current_user
    
    return permission_dependency


def require_role(role: str):
    """
    Decorator to require specific role
    
    Args:
        role: Required role
        
    Returns:
        Dependency function
    """
    def role_dependency(current_user: dict = Depends(get_current_user)):
        user_roles = current_user.get("roles", [])
        
        if role not in user_roles and "admin" not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient role. Required: {role}"
            )
        
        return current_user
    
    return role_dependency


# API Key authentication
async def authenticate_api_key(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Authenticate using API key
    
    Args:
        request: HTTP request
        db: Database session
        
    Returns:
        API key user data
        
    Raises:
        HTTPException: If API key authentication fails
    """
    api_key = request.headers.get("X-API-Key")
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required"
        )
    
    try:
        # Verify API key (this would be implemented with actual APIKey model)
        # For now, return mock API key data
        api_key_data = {
            "id": str(uuid4()),
            "name": "External API",
            "roles": ["api_user"],
            "is_active": True
        }
        
        if not api_key_data["is_active"]:
            raise AuthenticationError("API key is disabled")
        
        return api_key_data
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )


# Rate limiting utilities
class RateLimiter:
    """Rate limiting implementation"""
    
    def __init__(self, redis_client=None):
        self.redis_client = redis_client
    
    async def is_allowed(
        self,
        key: str,
        limit: int,
        window_seconds: int
    ) -> tuple[bool, Dict[str, Any]]:
        """
        Check if request is allowed under rate limit
        
        Args:
            key: Rate limit key (e.g., user ID, IP address)
            limit: Maximum requests allowed
            window_seconds: Time window in seconds
            
        Returns:
            Tuple of (is_allowed, rate_limit_info)
        """
        if not self.redis_client:
            # If no Redis, allow all requests
            return True, {"remaining": limit, "reset_time": None}
        
        try:
            current_time = datetime.utcnow().timestamp()
            window_start = current_time - window_seconds
            
            # Use Redis sliding window
            pipe = self.redis_client.pipeline()
            
            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)
            
            # Count current requests
            pipe.zcard(key)
            
            # Add current request
            pipe.zadd(key, {str(current_time): current_time})
            
            # Set expiration
            pipe.expire(key, window_seconds)
            
            results = await pipe.execute()
            current_requests = results[1]
            
            is_allowed = current_requests < limit
            remaining = max(0, limit - current_requests - 1)
            reset_time = current_time + window_seconds
            
            return is_allowed, {
                "remaining": remaining,
                "reset_time": reset_time,
                "limit": limit,
                "window_seconds": window_seconds
            }
            
        except Exception as e:
            # If Redis fails, allow request but log error
            print(f"Rate limiting error: {e}")
            return True, {"remaining": limit, "reset_time": None}


def rate_limit(requests_per_minute: int = 60):
    """
    Rate limiting decorator
    
    Args:
        requests_per_minute: Maximum requests per minute
        
    Returns:
        Dependency function
    """
    async def rate_limit_dependency(
        request: Request,
        current_user: dict = Depends(get_current_user)
    ):
        # This would be implemented with actual Redis client
        # For now, just return the user
        return current_user
    
    return rate_limit_dependency
