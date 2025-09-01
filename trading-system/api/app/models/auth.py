"""
Authentication Database Models

Comprehensive authentication models providing:
- User management with roles and permissions
- API key management for external access
- Session tracking and audit logging
- Password reset and security features
"""

import enum
from datetime import datetime
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, JSON, ForeignKey, Index, Table
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID, ENUM
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class UserStatus(str, enum.Enum):
    """User account status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"
    LOCKED = "locked"


class SessionStatus(str, enum.Enum):
    """Session status"""
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class APIKeyStatus(str, enum.Enum):
    """API key status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    REVOKED = "revoked"
    EXPIRED = "expired"


class AuditAction(str, enum.Enum):
    """Audit log actions"""
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    PASSWORD_CHANGED = "password_changed"
    PASSWORD_RESET = "password_reset"
    ACCOUNT_LOCKED = "account_locked"
    ACCOUNT_UNLOCKED = "account_unlocked"
    ROLE_CHANGED = "role_changed"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    PERMISSION_DENIED = "permission_denied"


# Association table for user roles (many-to-many)
user_roles = Table(
    'user_roles',
    Base.metadata,
    Column('user_id', PostgreSQLUUID(as_uuid=True), ForeignKey('users.id'), primary_key=True),
    Column('role_id', PostgreSQLUUID(as_uuid=True), ForeignKey('roles.id'), primary_key=True),
    Index('idx_user_roles_user_id', 'user_id'),
    Index('idx_user_roles_role_id', 'role_id')
)


class User(Base):
    """
    User model for authentication and authorization
    
    Stores user account information, authentication credentials,
    and security settings for the trading system.
    """
    __tablename__ = "users"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(50), unique=True, nullable=True, index=True)
    
    # Authentication
    password_hash = Column(String(255), nullable=False)
    salt = Column(String(32), nullable=False)
    
    # Profile information
    first_name = Column(String(100))
    last_name = Column(String(100))
    full_name = Column(String(200))
    phone = Column(String(20))
    timezone = Column(String(50), default="UTC")
    language = Column(String(10), default="en")
    
    # Account status
    status = Column(ENUM(UserStatus), nullable=False, default=UserStatus.PENDING_VERIFICATION, index=True)
    is_active = Column(Boolean, default=True, index=True)
    is_verified = Column(Boolean, default=False)
    is_superuser = Column(Boolean, default=False)
    
    # Security settings
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True))
    password_changed_at = Column(DateTime(timezone=True))
    last_login_at = Column(DateTime(timezone=True))
    last_login_ip = Column(String(45))  # IPv6 compatible
    
    # Two-factor authentication
    two_factor_enabled = Column(Boolean, default=False)
    two_factor_secret = Column(String(32))
    backup_codes = Column(JSON)  # List of backup codes
    
    # Email verification
    email_verification_token = Column(String(64))
    email_verification_expires = Column(DateTime(timezone=True))
    email_verified_at = Column(DateTime(timezone=True))
    
    # Password reset
    password_reset_token = Column(String(64))
    password_reset_expires = Column(DateTime(timezone=True))
    
    # Preferences
    preferences = Column(JSON, default=dict)  # User preferences and settings
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by = Column(PostgreSQLUUID(as_uuid=True))
    updated_by = Column(PostgreSQLUUID(as_uuid=True))
    
    # Relationships
    roles = relationship("Role", secondary=user_roles, back_populates="users")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    api_keys = relationship("APIKey", back_populates="user", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user")

    # Indexes
    __table_args__ = (
        Index('idx_users_email_status', 'email', 'status'),
        Index('idx_users_status_active', 'status', 'is_active'),
        Index('idx_users_last_login', 'last_login_at'),
        Index('idx_users_created_at', 'created_at'),
    )

    @property
    def display_name(self) -> str:
        """Get user display name"""
        if self.full_name:
            return self.full_name
        elif self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.username:
            return self.username
        else:
            return self.email

    @property
    def is_locked(self) -> bool:
        """Check if user account is locked"""
        if self.locked_until:
            return datetime.utcnow() < self.locked_until
        return False

    @property
    def role_names(self) -> List[str]:
        """Get list of role names"""
        return [role.name for role in self.roles]

    def has_role(self, role_name: str) -> bool:
        """Check if user has specific role"""
        return role_name in self.role_names

    def has_permission(self, permission: str) -> bool:
        """Check if user has specific permission"""
        for role in self.roles:
            if role.has_permission(permission):
                return True
        return False


class Role(Base):
    """
    Role model for role-based access control
    
    Defines roles and their associated permissions for
    controlling access to system resources.
    """
    __tablename__ = "roles"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(50), unique=True, nullable=False, index=True)
    display_name = Column(String(100), nullable=False)
    description = Column(Text)
    
    # Role configuration
    permissions = Column(JSON, nullable=False, default=list)  # List of permissions
    is_system_role = Column(Boolean, default=False)  # System-defined role
    is_active = Column(Boolean, default=True, index=True)
    
    # Hierarchy
    parent_role_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("roles.id"))
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by = Column(PostgreSQLUUID(as_uuid=True))
    
    # Relationships
    users = relationship("User", secondary=user_roles, back_populates="roles")
    parent_role = relationship("Role", remote_side=[id], backref="child_roles")

    # Indexes
    __table_args__ = (
        Index('idx_roles_name_active', 'name', 'is_active'),
        Index('idx_roles_system_active', 'is_system_role', 'is_active'),
    )

    def has_permission(self, permission: str) -> bool:
        """Check if role has specific permission"""
        if not self.permissions:
            return False
        
        # Admin role has all permissions
        if "*" in self.permissions:
            return True
        
        # Check specific permission
        if permission in self.permissions:
            return True
        
        # Check wildcard permissions
        permission_parts = permission.split(":")
        if len(permission_parts) == 2:
            resource, action = permission_parts
            wildcard_permission = f"{resource}:*"
            if wildcard_permission in self.permissions:
                return True
        
        # Check parent role permissions
        if self.parent_role:
            return self.parent_role.has_permission(permission)
        
        return False


class UserSession(Base):
    """
    User session tracking
    
    Tracks active user sessions for security monitoring
    and session management.
    """
    __tablename__ = "user_sessions"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # Session details
    session_token = Column(String(64), unique=True, nullable=False, index=True)
    refresh_token = Column(String(64), unique=True, nullable=False, index=True)
    status = Column(ENUM(SessionStatus), nullable=False, default=SessionStatus.ACTIVE, index=True)
    
    # Session metadata
    ip_address = Column(String(45))  # IPv6 compatible
    user_agent = Column(Text)
    device_info = Column(JSON)
    location = Column(JSON)  # Geolocation data
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_activity = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))
    
    # Relationships
    user = relationship("User", back_populates="sessions")

    # Indexes
    __table_args__ = (
        Index('idx_user_sessions_user_status', 'user_id', 'status'),
        Index('idx_user_sessions_expires', 'expires_at'),
        Index('idx_user_sessions_last_activity', 'last_activity'),
    )

    @property
    def is_expired(self) -> bool:
        """Check if session is expired"""
        return datetime.utcnow() > self.expires_at

    @property
    def is_active(self) -> bool:
        """Check if session is active"""
        return self.status == SessionStatus.ACTIVE and not self.is_expired


class APIKey(Base):
    """
    API key management
    
    Manages API keys for external system access with
    proper security controls and usage tracking.
    """
    __tablename__ = "api_keys"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # API key details
    name = Column(String(100), nullable=False)
    description = Column(Text)
    key_hash = Column(String(64), unique=True, nullable=False, index=True)
    key_prefix = Column(String(8), nullable=False)  # First 8 chars for identification
    
    # Access control
    permissions = Column(JSON, default=list)  # Specific permissions for this key
    allowed_ips = Column(JSON)  # List of allowed IP addresses
    rate_limit = Column(Integer, default=1000)  # Requests per hour
    
    # Status and lifecycle
    status = Column(ENUM(APIKeyStatus), nullable=False, default=APIKeyStatus.ACTIVE, index=True)
    is_active = Column(Boolean, default=True, index=True)
    
    # Usage tracking
    last_used_at = Column(DateTime(timezone=True))
    last_used_ip = Column(String(45))
    usage_count = Column(Integer, default=0)
    
    # Expiration
    expires_at = Column(DateTime(timezone=True))
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    revoked_at = Column(DateTime(timezone=True))
    revoked_by = Column(PostgreSQLUUID(as_uuid=True))
    revoked_reason = Column(String(255))
    
    # Relationships
    user = relationship("User", back_populates="api_keys")

    # Indexes
    __table_args__ = (
        Index('idx_api_keys_user_status', 'user_id', 'status'),
        Index('idx_api_keys_status_active', 'status', 'is_active'),
        Index('idx_api_keys_expires', 'expires_at'),
        Index('idx_api_keys_last_used', 'last_used_at'),
    )

    @property
    def is_expired(self) -> bool:
        """Check if API key is expired"""
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False

    @property
    def is_valid(self) -> bool:
        """Check if API key is valid for use"""
        return (
            self.status == APIKeyStatus.ACTIVE and
            self.is_active and
            not self.is_expired
        )

    def has_permission(self, permission: str) -> bool:
        """Check if API key has specific permission"""
        if not self.permissions:
            # If no specific permissions, inherit from user
            return self.user.has_permission(permission)
        
        # Check API key specific permissions
        if "*" in self.permissions:
            return True
        
        if permission in self.permissions:
            return True
        
        # Check wildcard permissions
        permission_parts = permission.split(":")
        if len(permission_parts) == 2:
            resource, action = permission_parts
            wildcard_permission = f"{resource}:*"
            if wildcard_permission in self.permissions:
                return True
        
        return False


class AuditLog(Base):
    """
    Security audit logging
    
    Comprehensive audit trail for security events,
    user actions, and system access.
    """
    __tablename__ = "audit_logs"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Event details
    action = Column(ENUM(AuditAction), nullable=False, index=True)
    resource = Column(String(100), index=True)  # Resource being accessed
    resource_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    
    # User context
    user_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("users.id"), index=True)
    session_id = Column(PostgreSQLUUID(as_uuid=True))
    api_key_id = Column(PostgreSQLUUID(as_uuid=True))
    
    # Request context
    ip_address = Column(String(45), index=True)
    user_agent = Column(Text)
    request_method = Column(String(10))
    request_path = Column(String(500))
    request_params = Column(JSON)
    
    # Event metadata
    success = Column(Boolean, nullable=False, index=True)
    error_message = Column(Text)
    additional_data = Column(JSON)
    
    # Performance metrics
    response_time_ms = Column(Integer)
    
    # Timestamp
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    user = relationship("User", back_populates="audit_logs")

    # Indexes
    __table_args__ = (
        Index('idx_audit_logs_user_action', 'user_id', 'action'),
        Index('idx_audit_logs_action_timestamp', 'action', 'timestamp'),
        Index('idx_audit_logs_success_timestamp', 'success', 'timestamp'),
        Index('idx_audit_logs_ip_timestamp', 'ip_address', 'timestamp'),
        Index('idx_audit_logs_resource', 'resource', 'resource_id'),
    )


class PasswordHistory(Base):
    """
    Password history tracking
    
    Prevents password reuse by maintaining history
    of previous password hashes.
    """
    __tablename__ = "password_history"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # Password details
    password_hash = Column(String(255), nullable=False)
    salt = Column(String(32), nullable=False)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User")

    # Indexes
    __table_args__ = (
        Index('idx_password_history_user_created', 'user_id', 'created_at'),
    )


class LoginAttempt(Base):
    """
    Login attempt tracking
    
    Tracks login attempts for security monitoring
    and brute force protection.
    """
    __tablename__ = "login_attempts"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Attempt details
    email = Column(String(255), nullable=False, index=True)
    ip_address = Column(String(45), nullable=False, index=True)
    user_agent = Column(Text)
    
    # Result
    success = Column(Boolean, nullable=False, index=True)
    failure_reason = Column(String(100))
    
    # User context (if successful)
    user_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("users.id"), index=True)
    
    # Timestamp
    attempted_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    user = relationship("User")

    # Indexes
    __table_args__ = (
        Index('idx_login_attempts_email_ip', 'email', 'ip_address'),
        Index('idx_login_attempts_ip_attempted', 'ip_address', 'attempted_at'),
        Index('idx_login_attempts_success_attempted', 'success', 'attempted_at'),
    )
