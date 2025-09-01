"""
Authentication Schemas

Comprehensive authentication schemas providing:
- User registration and login
- JWT token management
- Role and permission management
- API key management
- Security audit schemas
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, validator
from enum import Enum

from app.models.auth import UserStatus, SessionStatus, APIKeyStatus, AuditAction


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class TokenType(str, Enum):
    """Token types"""
    ACCESS = "access"
    REFRESH = "refresh"


class AuthMethod(str, Enum):
    """Authentication methods"""
    PASSWORD = "password"
    API_KEY = "api_key"
    TWO_FACTOR = "two_factor"


# =============================================================================
# USER SCHEMAS
# =============================================================================

class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    phone: Optional[str] = None
    timezone: str = "UTC"
    language: str = "en"


class UserCreate(UserBase):
    """User creation schema"""
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str
    roles: Optional[List[str]] = Field(default_factory=list)
    
    @validator('confirm_password')
    def passwords_match(cls, v, values, **kwargs):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v
    
    @validator('password')
    def validate_password_strength(cls, v):
        """Validate password strength"""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError('Password must contain at least one special character')
        
        return v


class UserUpdate(BaseModel):
    """User update schema"""
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    phone: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    status: Optional[UserStatus] = None
    is_active: Optional[bool] = None
    roles: Optional[List[str]] = None
    preferences: Optional[Dict[str, Any]] = None


class UserResponse(UserBase):
    """User response schema"""
    id: UUID
    status: UserStatus
    is_active: bool
    is_verified: bool
    is_superuser: bool
    roles: List[str] = Field(default_factory=list)
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserProfile(UserResponse):
    """Extended user profile schema"""
    two_factor_enabled: bool
    failed_login_attempts: int
    preferences: Dict[str, Any] = Field(default_factory=dict)
    session_count: int = 0
    api_key_count: int = 0


class UserList(BaseModel):
    """User list response schema"""
    users: List[UserResponse]
    total: int
    page: int
    size: int
    pages: int


# =============================================================================
# AUTHENTICATION SCHEMAS
# =============================================================================

class LoginRequest(BaseModel):
    """Login request schema"""
    email: EmailStr
    password: str
    remember_me: bool = False
    two_factor_code: Optional[str] = None


class LoginResponse(BaseModel):
    """Login response schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
    requires_two_factor: bool = False


class RefreshTokenRequest(BaseModel):
    """Refresh token request schema"""
    refresh_token: str


class TokenResponse(BaseModel):
    """Token response schema"""
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int


class PasswordChangeRequest(BaseModel):
    """Password change request schema"""
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str
    
    @validator('confirm_password')
    def passwords_match(cls, v, values, **kwargs):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


class PasswordResetRequest(BaseModel):
    """Password reset request schema"""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Password reset confirmation schema"""
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str
    
    @validator('confirm_password')
    def passwords_match(cls, v, values, **kwargs):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


class EmailVerificationRequest(BaseModel):
    """Email verification request schema"""
    email: EmailStr


class EmailVerificationConfirm(BaseModel):
    """Email verification confirmation schema"""
    token: str


# =============================================================================
# TWO-FACTOR AUTHENTICATION SCHEMAS
# =============================================================================

class TwoFactorSetupResponse(BaseModel):
    """Two-factor authentication setup response"""
    secret: str
    qr_code_url: str
    backup_codes: List[str]


class TwoFactorEnableRequest(BaseModel):
    """Two-factor authentication enable request"""
    code: str
    password: str


class TwoFactorDisableRequest(BaseModel):
    """Two-factor authentication disable request"""
    password: str
    code: Optional[str] = None
    backup_code: Optional[str] = None


class TwoFactorVerifyRequest(BaseModel):
    """Two-factor authentication verification request"""
    code: str


class BackupCodesResponse(BaseModel):
    """Backup codes response schema"""
    backup_codes: List[str]


# =============================================================================
# ROLE SCHEMAS
# =============================================================================

class RoleBase(BaseModel):
    """Base role schema"""
    name: str = Field(..., min_length=1, max_length=50)
    display_name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)


class RoleCreate(RoleBase):
    """Role creation schema"""
    parent_role_id: Optional[UUID] = None


class RoleUpdate(BaseModel):
    """Role update schema"""
    display_name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
    parent_role_id: Optional[UUID] = None


class RoleResponse(RoleBase):
    """Role response schema"""
    id: UUID
    is_system_role: bool
    is_active: bool
    parent_role_id: Optional[UUID] = None
    user_count: int = 0
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class RoleList(BaseModel):
    """Role list response schema"""
    roles: List[RoleResponse]
    total: int
    page: int
    size: int
    pages: int


class PermissionResponse(BaseModel):
    """Permission response schema"""
    name: str
    resource: str
    action: str
    description: str


class PermissionList(BaseModel):
    """Permission list response schema"""
    permissions: List[PermissionResponse]
    total: int


# =============================================================================
# API KEY SCHEMAS
# =============================================================================

class APIKeyBase(BaseModel):
    """Base API key schema"""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)
    allowed_ips: Optional[List[str]] = None
    rate_limit: int = Field(default=1000, ge=1, le=10000)
    expires_at: Optional[datetime] = None


class APIKeyCreate(APIKeyBase):
    """API key creation schema"""
    pass


class APIKeyUpdate(BaseModel):
    """API key update schema"""
    name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    allowed_ips: Optional[List[str]] = None
    rate_limit: Optional[int] = Field(None, ge=1, le=10000)
    expires_at: Optional[datetime] = None
    is_active: Optional[bool] = None


class APIKeyResponse(APIKeyBase):
    """API key response schema"""
    id: UUID
    key_prefix: str
    status: APIKeyStatus
    is_active: bool
    last_used_at: Optional[datetime] = None
    last_used_ip: Optional[str] = None
    usage_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class APIKeyCreateResponse(APIKeyResponse):
    """API key creation response with full key"""
    api_key: str  # Only returned on creation


class APIKeyList(BaseModel):
    """API key list response schema"""
    api_keys: List[APIKeyResponse]
    total: int
    page: int
    size: int
    pages: int


# =============================================================================
# SESSION SCHEMAS
# =============================================================================

class SessionResponse(BaseModel):
    """Session response schema"""
    id: UUID
    status: SessionStatus
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    device_info: Optional[Dict[str, Any]] = None
    location: Optional[Dict[str, Any]] = None
    created_at: datetime
    last_activity: datetime
    expires_at: datetime
    is_current: bool = False
    
    class Config:
        from_attributes = True


class SessionList(BaseModel):
    """Session list response schema"""
    sessions: List[SessionResponse]
    total: int
    active_sessions: int


class SessionRevokeRequest(BaseModel):
    """Session revoke request schema"""
    session_ids: List[UUID]
    revoke_all: bool = False


# =============================================================================
# AUDIT SCHEMAS
# =============================================================================

class AuditLogResponse(BaseModel):
    """Audit log response schema"""
    id: UUID
    action: AuditAction
    resource: Optional[str] = None
    resource_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    api_key_id: Optional[UUID] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_method: Optional[str] = None
    request_path: Optional[str] = None
    success: bool
    error_message: Optional[str] = None
    response_time_ms: Optional[int] = None
    timestamp: datetime
    
    class Config:
        from_attributes = True


class AuditLogList(BaseModel):
    """Audit log list response schema"""
    logs: List[AuditLogResponse]
    total: int
    page: int
    size: int
    pages: int


class AuditLogFilter(BaseModel):
    """Audit log filter schema"""
    user_id: Optional[UUID] = None
    action: Optional[AuditAction] = None
    resource: Optional[str] = None
    ip_address: Optional[str] = None
    success: Optional[bool] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


# =============================================================================
# SECURITY SCHEMAS
# =============================================================================

class SecuritySettingsResponse(BaseModel):
    """Security settings response schema"""
    password_policy: Dict[str, Any]
    session_timeout: int
    max_login_attempts: int
    lockout_duration: int
    two_factor_required: bool
    api_key_expiration: int


class SecurityStatsResponse(BaseModel):
    """Security statistics response schema"""
    total_users: int
    active_users: int
    locked_users: int
    total_sessions: int
    active_sessions: int
    total_api_keys: int
    active_api_keys: int
    failed_logins_24h: int
    successful_logins_24h: int
    security_events_24h: int


class LoginAttemptResponse(BaseModel):
    """Login attempt response schema"""
    id: UUID
    email: str
    ip_address: str
    user_agent: Optional[str] = None
    success: bool
    failure_reason: Optional[str] = None
    attempted_at: datetime
    
    class Config:
        from_attributes = True


class LoginAttemptList(BaseModel):
    """Login attempt list response schema"""
    attempts: List[LoginAttemptResponse]
    total: int
    page: int
    size: int
    pages: int


class SecurityHealthResponse(BaseModel):
    """Security health response schema"""
    status: str
    database_connected: bool
    authentication_service_status: str
    session_cleanup_status: str
    audit_logging_status: str
    failed_login_rate: float
    active_threats: int
    last_security_scan: Optional[datetime] = None
    recommendations: List[str] = Field(default_factory=list)


# =============================================================================
# RATE LIMITING SCHEMAS
# =============================================================================

class RateLimitInfo(BaseModel):
    """Rate limit information schema"""
    limit: int
    remaining: int
    reset_time: Optional[datetime] = None
    window_seconds: int


class RateLimitResponse(BaseModel):
    """Rate limit response schema"""
    message: str
    rate_limit: RateLimitInfo
    retry_after: int


# =============================================================================
# COMMON RESPONSE SCHEMAS
# =============================================================================

class MessageResponse(BaseModel):
    """Generic message response schema"""
    message: str
    success: bool = True
    data: Optional[Dict[str, Any]] = None


class ErrorResponse(BaseModel):
    """Error response schema"""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ValidationErrorResponse(BaseModel):
    """Validation error response schema"""
    error: str = "validation_error"
    message: str
    field_errors: List[Dict[str, str]]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# PAGINATION SCHEMAS
# =============================================================================

class PaginationParams(BaseModel):
    """Pagination parameters schema"""
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)
    sort_by: Optional[str] = None
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")


class FilterParams(BaseModel):
    """Common filter parameters schema"""
    search: Optional[str] = None
    status: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
