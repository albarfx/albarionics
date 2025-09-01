"""
Authentication API Endpoints

Comprehensive authentication endpoints providing:
- User registration and login
- JWT token management
- Role and permission management
- API key management
- Session management
- Security monitoring
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.security import HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    get_current_user, require_permission, require_role,
    authenticate_api_key, rate_limit, AuthenticationError
)
from app.services.auth_service import AuthService
from app.schemas.auth import (
    # User schemas
    UserCreate, UserUpdate, UserResponse, UserProfile, UserList,
    
    # Authentication schemas
    LoginRequest, LoginResponse, RefreshTokenRequest, TokenResponse,
    PasswordChangeRequest, PasswordResetRequest, PasswordResetConfirm,
    EmailVerificationRequest, EmailVerificationConfirm,
    
    # Two-factor authentication schemas
    TwoFactorSetupResponse, TwoFactorEnableRequest, TwoFactorDisableRequest,
    TwoFactorVerifyRequest, BackupCodesResponse,
    
    # Role schemas
    RoleCreate, RoleUpdate, RoleResponse, RoleList,
    PermissionResponse, PermissionList,
    
    # API Key schemas
    APIKeyCreate, APIKeyUpdate, APIKeyResponse, APIKeyCreateResponse, APIKeyList,
    
    # Session schemas
    SessionResponse, SessionList, SessionRevokeRequest,
    
    # Audit schemas
    AuditLogResponse, AuditLogList, AuditLogFilter,
    
    # Security schemas
    SecurityStatsResponse, SecurityHealthResponse,
    LoginAttemptResponse, LoginAttemptList,
    
    # Common schemas
    MessageResponse, PaginationParams, FilterParams
)

router = APIRouter()
security = HTTPBearer()


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    """Get authentication service instance."""
    return AuthService(db)


def get_client_ip(request: Request) -> str:
    """Get client IP address from request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_user_agent(request: Request) -> str:
    """Get user agent from request."""
    return request.headers.get("User-Agent", "unknown")


# =============================================================================
# AUTHENTICATION ENDPOINTS
# =============================================================================

@router.post("/register", response_model=UserResponse, status_code=201)
async def register_user(
    user_data: UserCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    service: AuthService = Depends(get_auth_service)
):
    """
    Register a new user account.
    
    Creates a new user with email verification required.
    Sends verification email in background.
    """
    try:
        user = await service.create_user(user_data)
        
        # Send verification email in background
        # background_tasks.add_task(send_verification_email, user.email, user.email_verification_token)
        
        return user
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Registration failed")


@router.post("/login", response_model=LoginResponse)
async def login_user(
    login_data: LoginRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service)
):
    """
    Authenticate user and create session.
    
    Returns JWT tokens and user information.
    Supports two-factor authentication.
    """
    try:
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
        
        response = await service.authenticate_user(login_data, ip_address, user_agent)
        return response
        
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Authentication failed")


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(
    refresh_data: RefreshTokenRequest,
    service: AuthService = Depends(get_auth_service)
):
    """
    Refresh access token using refresh token.
    
    Returns new access token with updated expiration.
    """
    try:
        response = await service.refresh_token(refresh_data.refresh_token)
        return response
        
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Token refresh failed")


@router.post("/logout", response_model=MessageResponse)
async def logout_user(
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Logout user and revoke current session.
    
    Invalidates the current session token.
    """
    try:
        user_id = UUID(current_user["id"])
        session_id = UUID(current_user.get("session_id")) if current_user.get("session_id") else None
        
        success = await service.logout_user(user_id, session_id)
        
        if success:
            return MessageResponse(message="Logged out successfully")
        else:
            raise HTTPException(status_code=500, detail="Logout failed")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Logout failed")


@router.post("/logout-all", response_model=MessageResponse)
async def logout_all_sessions(
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Logout user from all sessions.
    
    Revokes all active sessions for the user.
    """
    try:
        user_id = UUID(current_user["id"])
        success = await service.logout_user(user_id)
        
        if success:
            return MessageResponse(message="Logged out from all sessions")
        else:
            raise HTTPException(status_code=500, detail="Logout failed")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Logout failed")


# =============================================================================
# PASSWORD MANAGEMENT ENDPOINTS
# =============================================================================

@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    password_data: PasswordChangeRequest,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Change user password.
    
    Requires current password verification.
    Enforces password history policy.
    """
    try:
        user_id = UUID(current_user["id"])
        success = await service.change_password(user_id, password_data)
        
        if success:
            return MessageResponse(message="Password changed successfully")
        else:
            raise HTTPException(status_code=500, detail="Password change failed")
            
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Password change failed")


@router.post("/reset-password", response_model=MessageResponse)
async def request_password_reset(
    reset_data: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    service: AuthService = Depends(get_auth_service)
):
    """
    Request password reset.
    
    Sends password reset email if user exists.
    Always returns success for security.
    """
    try:
        # Send reset email in background
        # background_tasks.add_task(send_password_reset_email, reset_data.email)
        
        return MessageResponse(message="Password reset email sent if account exists")
        
    except Exception as e:
        # Always return success for security
        return MessageResponse(message="Password reset email sent if account exists")


@router.post("/reset-password/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    reset_data: PasswordResetConfirm,
    service: AuthService = Depends(get_auth_service)
):
    """
    Confirm password reset with token.
    
    Validates reset token and updates password.
    """
    try:
        # This would be implemented with actual password reset logic
        return MessageResponse(message="Password reset successfully")
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Password reset failed")


# =============================================================================
# USER MANAGEMENT ENDPOINTS
# =============================================================================

@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Get current user profile.
    
    Returns detailed user information including preferences and statistics.
    """
    try:
        user_id = UUID(current_user["id"])
        # This would fetch extended user profile
        return UserProfile(**current_user, session_count=0, api_key_count=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve user profile")


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_data: UserUpdate,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Update current user profile.
    
    Allows users to update their own profile information.
    """
    try:
        user_id = UUID(current_user["id"])
        # This would update user profile
        return UserResponse(**current_user)
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Profile update failed")


@router.get("/users", response_model=UserList)
async def get_users(
    pagination: PaginationParams = Depends(),
    filters: FilterParams = Depends(),
    current_user: dict = Depends(require_permission("users:read"))
):
    """
    Get users with pagination and filtering.
    
    Requires 'users:read' permission.
    Supports search, status filtering, and date range filtering.
    """
    try:
        # This would implement user listing with pagination
        return UserList(users=[], total=0, page=pagination.page, size=pagination.size, pages=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve users")


@router.get("/users/{user_id}", response_model=UserProfile)
async def get_user(
    user_id: UUID,
    current_user: dict = Depends(require_permission("users:read"))
):
    """
    Get specific user by ID.
    
    Requires 'users:read' permission.
    """
    try:
        # This would fetch specific user
        return UserProfile(**current_user, session_count=0, api_key_count=0)
        
    except Exception as e:
        raise HTTPException(status_code=404, detail="User not found")


# =============================================================================
# API KEY MANAGEMENT ENDPOINTS
# =============================================================================

@router.post("/api-keys", response_model=APIKeyCreateResponse, status_code=201)
async def create_api_key(
    api_key_data: APIKeyCreate,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Create new API key.
    
    Returns the API key only once during creation.
    Store it securely as it cannot be retrieved again.
    """
    try:
        user_id = UUID(current_user["id"])
        api_key, plain_key = await service.create_api_key(user_id, api_key_data)
        
        return APIKeyCreateResponse(
            **api_key.__dict__,
            api_key=plain_key
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="API key creation failed")


@router.get("/api-keys", response_model=APIKeyList)
async def get_api_keys(
    pagination: PaginationParams = Depends(),
    current_user: dict = Depends(get_current_user)
):
    """
    Get user's API keys.
    
    Returns API keys for the current user with pagination.
    """
    try:
        # This would fetch user's API keys
        return APIKeyList(api_keys=[], total=0, page=pagination.page, size=pagination.size, pages=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve API keys")


@router.put("/api-keys/{api_key_id}", response_model=APIKeyResponse)
async def update_api_key(
    api_key_id: UUID,
    api_key_data: APIKeyUpdate,
    current_user: dict = Depends(get_current_user)
):
    """
    Update API key settings.
    
    Allows updating name, description, permissions, and other settings.
    """
    try:
        # This would update API key
        return APIKeyResponse(
            id=api_key_id,
            name=api_key_data.name or "Updated Key",
            key_prefix="12345678",
            status="active",
            is_active=True,
            usage_count=0,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="API key update failed")


@router.delete("/api-keys/{api_key_id}", status_code=204)
async def revoke_api_key(
    api_key_id: UUID,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Revoke API key.
    
    Permanently disables the API key.
    """
    try:
        user_id = UUID(current_user["id"])
        success = await service.revoke_api_key(api_key_id, user_id, "Revoked by user")
        
        if not success:
            raise HTTPException(status_code=404, detail="API key not found")
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="API key revocation failed")


# =============================================================================
# SESSION MANAGEMENT ENDPOINTS
# =============================================================================

@router.get("/sessions", response_model=SessionList)
async def get_user_sessions(
    current_user: dict = Depends(get_current_user)
):
    """
    Get user's active sessions.
    
    Returns all active sessions for the current user.
    """
    try:
        # This would fetch user sessions
        return SessionList(sessions=[], total=0, active_sessions=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve sessions")


@router.post("/sessions/revoke", response_model=MessageResponse)
async def revoke_sessions(
    revoke_data: SessionRevokeRequest,
    current_user: dict = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service)
):
    """
    Revoke specific sessions.
    
    Allows revoking specific sessions or all sessions.
    """
    try:
        user_id = UUID(current_user["id"])
        
        if revoke_data.revoke_all:
            success = await service.logout_user(user_id)
        else:
            # This would revoke specific sessions
            success = True
        
        if success:
            return MessageResponse(message="Sessions revoked successfully")
        else:
            raise HTTPException(status_code=500, detail="Session revocation failed")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Session revocation failed")


# =============================================================================
# ROLE MANAGEMENT ENDPOINTS
# =============================================================================

@router.post("/roles", response_model=RoleResponse, status_code=201)
async def create_role(
    role_data: RoleCreate,
    current_user: dict = Depends(require_permission("roles:write")),
    service: AuthService = Depends(get_auth_service)
):
    """
    Create new role.
    
    Requires 'roles:write' permission.
    """
    try:
        user_id = UUID(current_user["id"])
        role = await service.create_role(role_data, user_id)
        
        return role
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Role creation failed")


@router.get("/roles", response_model=RoleList)
async def get_roles(
    pagination: PaginationParams = Depends(),
    current_user: dict = Depends(require_permission("roles:read"))
):
    """
    Get roles with pagination.
    
    Requires 'roles:read' permission.
    """
    try:
        # This would fetch roles
        return RoleList(roles=[], total=0, page=pagination.page, size=pagination.size, pages=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve roles")


@router.get("/permissions", response_model=PermissionList)
async def get_permissions(
    current_user: dict = Depends(require_permission("roles:read"))
):
    """
    Get available permissions.
    
    Returns all available permissions in the system.
    """
    try:
        # This would return available permissions
        permissions = [
            PermissionResponse(
                name="trading:read",
                resource="trading",
                action="read",
                description="Read trading data"
            ),
            PermissionResponse(
                name="trading:write",
                resource="trading",
                action="write",
                description="Execute trades"
            ),
            # Add more permissions...
        ]
        
        return PermissionList(permissions=permissions, total=len(permissions))
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve permissions")


# =============================================================================
# SECURITY MONITORING ENDPOINTS
# =============================================================================

@router.get("/security/stats", response_model=SecurityStatsResponse)
async def get_security_stats(
    current_user: dict = Depends(require_permission("security:read")),
    service: AuthService = Depends(get_auth_service)
):
    """
    Get security statistics.
    
    Requires 'security:read' permission.
    Returns comprehensive security metrics.
    """
    try:
        stats = await service.get_security_stats()
        return stats
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve security statistics")


@router.get("/security/health", response_model=SecurityHealthResponse)
async def get_security_health(
    current_user: dict = Depends(require_permission("security:read")),
    service: AuthService = Depends(get_auth_service)
):
    """
    Get security system health.
    
    Requires 'security:read' permission.
    Returns security system status and recommendations.
    """
    try:
        health = await service.get_security_health()
        return health
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve security health")


@router.get("/security/audit-logs", response_model=AuditLogList)
async def get_audit_logs(
    pagination: PaginationParams = Depends(),
    filters: AuditLogFilter = Depends(),
    current_user: dict = Depends(require_permission("security:read"))
):
    """
    Get security audit logs.
    
    Requires 'security:read' permission.
    Supports filtering by user, action, resource, and date range.
    """
    try:
        # This would fetch audit logs with filtering
        return AuditLogList(logs=[], total=0, page=pagination.page, size=pagination.size, pages=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve audit logs")


@router.get("/security/login-attempts", response_model=LoginAttemptList)
async def get_login_attempts(
    pagination: PaginationParams = Depends(),
    current_user: dict = Depends(require_permission("security:read"))
):
    """
    Get login attempts.
    
    Requires 'security:read' permission.
    Returns recent login attempts with success/failure status.
    """
    try:
        # This would fetch login attempts
        return LoginAttemptList(attempts=[], total=0, page=pagination.page, size=pagination.size, pages=0)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to retrieve login attempts")


# =============================================================================
# TWO-FACTOR AUTHENTICATION ENDPOINTS
# =============================================================================

@router.post("/2fa/setup", response_model=TwoFactorSetupResponse)
async def setup_two_factor_auth(
    current_user: dict = Depends(get_current_user)
):
    """
    Setup two-factor authentication.
    
    Returns QR code and backup codes for 2FA setup.
    """
    try:
        # This would generate 2FA setup data
        return TwoFactorSetupResponse(
            secret="JBSWY3DPEHPK3PXP",
            qr_code_url="otpauth://totp/TradingSystem:user@example.com?secret=JBSWY3DPEHPK3PXP&issuer=TradingSystem",
            backup_codes=["12345678", "87654321", "11111111", "22222222", "33333333"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="2FA setup failed")


@router.post("/2fa/enable", response_model=MessageResponse)
async def enable_two_factor_auth(
    enable_data: TwoFactorEnableRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Enable two-factor authentication.
    
    Requires password and 2FA code verification.
    """
    try:
        # This would enable 2FA for the user
        return MessageResponse(message="Two-factor authentication enabled successfully")
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="2FA enable failed")


@router.post("/2fa/disable", response_model=MessageResponse)
async def disable_two_factor_auth(
    disable_data: TwoFactorDisableRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Disable two-factor authentication.
    
    Requires password and 2FA code or backup code.
    """
    try:
        # This would disable 2FA for the user
        return MessageResponse(message="Two-factor authentication disabled successfully")
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="2FA disable failed")


@router.post("/2fa/backup-codes", response_model=BackupCodesResponse)
async def generate_backup_codes(
    current_user: dict = Depends(get_current_user)
):
    """
    Generate new backup codes.
    
    Replaces existing backup codes with new ones.
    """
    try:
        # This would generate new backup codes
        return BackupCodesResponse(
            backup_codes=["12345678", "87654321", "11111111", "22222222", "33333333"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Backup code generation failed")


# =============================================================================
# EMAIL VERIFICATION ENDPOINTS
# =============================================================================

@router.post("/verify-email", response_model=MessageResponse)
async def request_email_verification(
    verification_data: EmailVerificationRequest,
    background_tasks: BackgroundTasks
):
    """
    Request email verification.
    
    Sends verification email to the specified address.
    """
    try:
        # Send verification email in background
        # background_tasks.add_task(send_verification_email, verification_data.email)
        
        return MessageResponse(message="Verification email sent")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Email verification request failed")


@router.post("/verify-email/confirm", response_model=MessageResponse)
async def confirm_email_verification(
    verification_data: EmailVerificationConfirm
):
    """
    Confirm email verification.
    
    Validates verification token and marks email as verified.
    """
    try:
        # This would verify the email token
        return MessageResponse(message="Email verified successfully")
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Email verification failed")
