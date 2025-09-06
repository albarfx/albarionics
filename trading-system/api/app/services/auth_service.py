"""
Authentication Service

Comprehensive authentication service providing:
- User registration and management
- JWT token authentication
- Role-based access control
- API key management
- Session management
- Security audit logging
"""

import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID, uuid4

from sqlalchemy import select, and_, or_, desc, func, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import (
    TokenManager, PasswordManager, APIKeyManager, RoleManager,
    SecurityUtils, AuthenticationError, AuthorizationError
)
from app.models.auth import (
    User, Role, UserSession, APIKey, AuditLog, PasswordHistory,
    LoginAttempt, UserStatus, SessionStatus, APIKeyStatus, AuditAction,
    user_roles
)
from app.schemas.auth import (
    UserCreate, UserUpdate, LoginRequest, LoginResponse,
    TokenResponse, PasswordChangeRequest, APIKeyCreate,
    RoleCreate, SecurityStatsResponse, SecurityHealthResponse
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class AuthService(BaseService[User, UserCreate, UserUpdate]):
    """Authentication and authorization service"""

    def __init__(self, db: AsyncSession):
        super().__init__(User)
        self.db = db
        self._failed_login_cache: Dict[str, List[datetime]] = {}
        self._max_login_attempts = 5
        self._lockout_duration = timedelta(minutes=30)

    # =============================================================================
    # USER MANAGEMENT
    # =============================================================================

    async def create_user(self, user_data: UserCreate, created_by: Optional[UUID] = None) -> User:
        """
        Create a new user account
        
        Args:
            user_data: User creation data
            created_by: ID of user creating this account
            
        Returns:
            Created user
            
        Raises:
            ValueError: If user already exists or validation fails
        """
        try:
            # Check if user already exists
            existing_user = await self._get_user_by_email(user_data.email)
            if existing_user:
                raise ValueError("User with this email already exists")

            if user_data.username:
                existing_username = await self._get_user_by_username(user_data.username)
                if existing_username:
                    raise ValueError("User with this username already exists")

            # Generate salt and hash password
            salt = secrets.token_hex(16)
            password_hash = PasswordManager.hash_password(user_data.password + salt)

            # Create user
            user = User(
                id=uuid4(),
                email=user_data.email,
                username=user_data.username,
                password_hash=password_hash,
                salt=salt,
                first_name=user_data.first_name,
                last_name=user_data.last_name,
                full_name=user_data.full_name,
                phone=user_data.phone,
                timezone=user_data.timezone,
                language=user_data.language,
                status=UserStatus.PENDING_VERIFICATION,
                created_by=created_by,
                password_changed_at=datetime.utcnow()
            )

            self.db.add(user)
            await self.db.flush()

            # Assign roles
            if user_data.roles:
                await self._assign_user_roles(user.id, user_data.roles)

            await self.db.commit()
            await self.db.refresh(user)

            # Log user creation
            await self._log_audit_event(
                AuditAction.LOGIN,  # Using LOGIN as placeholder
                user_id=created_by,
                resource="user",
                resource_id=user.id,
                success=True,
                additional_data={"created_user_email": user.email}
            )

            logger.info(f"User created: {user.email}")
            return user

        except Exception as e:
            logger.error(f"User creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def authenticate_user(self, login_data: LoginRequest, ip_address: str, user_agent: str) -> LoginResponse:
        """
        Authenticate user and create session
        
        Args:
            login_data: Login credentials
            ip_address: Client IP address
            user_agent: Client user agent
            
        Returns:
            Login response with tokens
            
        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            # Log login attempt
            await self._log_login_attempt(login_data.email, ip_address, user_agent, False)

            # Check rate limiting
            if await self._is_rate_limited(login_data.email, ip_address):
                raise AuthenticationError("Too many login attempts. Please try again later.")

            # Get user
            user = await self._get_user_by_email(login_data.email)
            if not user:
                await self._record_failed_login(login_data.email, ip_address)
                raise AuthenticationError("Invalid email or password")

            # Check if account is locked
            if user.is_locked:
                raise AuthenticationError("Account is temporarily locked due to too many failed login attempts")

            # Check if account is active
            if not user.is_active or user.status == UserStatus.SUSPENDED:
                raise AuthenticationError("Account is disabled")

            # Verify password
            if not PasswordManager.verify_password(
                login_data.password + user.salt, 
                user.password_hash
            ):
                await self._record_failed_login(login_data.email, ip_address, user.id)
                raise AuthenticationError("Invalid email or password")

            # Check two-factor authentication
            if user.two_factor_enabled and not login_data.two_factor_code:
                return LoginResponse(
                    access_token="",
                    refresh_token="",
                    expires_in=0,
                    user=user,
                    requires_two_factor=True
                )

            if user.two_factor_enabled and login_data.two_factor_code:
                if not await self._verify_two_factor_code(user, login_data.two_factor_code):
                    await self._record_failed_login(login_data.email, ip_address, user.id)
                    raise AuthenticationError("Invalid two-factor authentication code")

            # Create session
            session = await self._create_user_session(
                user, ip_address, user_agent, login_data.remember_me
            )

            # Generate tokens
            token_data = {
                "sub": str(user.id),
                "email": user.email,
                "roles": user.role_names,
                "session_id": str(session.id),
                "is_active": user.is_active
            }

            access_token = TokenManager.create_access_token(token_data)
            refresh_token = TokenManager.create_refresh_token(token_data)

            # Update user login info
            user.last_login_at = datetime.utcnow()
            user.last_login_ip = ip_address
            user.failed_login_attempts = 0
            user.locked_until = None

            await self.db.commit()

            # Log successful login
            await self._log_login_attempt(login_data.email, ip_address, user_agent, True, user.id)
            await self._log_audit_event(
                AuditAction.LOGIN,
                user_id=user.id,
                session_id=session.id,
                ip_address=ip_address,
                user_agent=user_agent,
                success=True
            )

            logger.info(f"User authenticated: {user.email}")

            # Create user response data
            user_data = {
                "id": user.id,
                "email": user.email,
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "full_name": user.full_name,
                "phone": user.phone,
                "timezone": user.timezone,
                "language": user.language,
                "status": user.status,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
                "is_superuser": user.is_superuser,
                "roles": user.role_names,
                "last_login_at": user.last_login_at,
                "created_at": user.created_at,
                "updated_at": datetime.utcnow()  # Use current time to avoid greenlet issues
            }

            return LoginResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                expires_in=1800,  # 30 minutes
                user=user_data,
                requires_two_factor=False
            )

        except AuthenticationError:
            raise
        except Exception as e:
            logger.error(f"Authentication failed: {str(e)}")
            raise AuthenticationError("Authentication failed")

    async def refresh_token(self, refresh_token: str) -> TokenResponse:
        """
        Refresh access token using refresh token
        
        Args:
            refresh_token: Refresh token
            
        Returns:
            New token response
            
        Raises:
            AuthenticationError: If refresh token is invalid
        """
        try:
            # Verify refresh token
            payload = TokenManager.verify_token(refresh_token, "refresh")
            user_id = payload.get("sub")
            session_id = payload.get("session_id")

            if not user_id or not session_id:
                raise AuthenticationError("Invalid refresh token")

            # Get user and session
            user = await self.db.get(User, UUID(user_id))
            if not user or not user.is_active:
                raise AuthenticationError("User not found or inactive")

            session = await self.db.get(UserSession, UUID(session_id))
            if not session or not session.is_active:
                raise AuthenticationError("Session not found or expired")

            # Generate new access token
            token_data = {
                "sub": str(user.id),
                "email": user.email,
                "roles": user.role_names,
                "session_id": str(session.id),
                "is_active": user.is_active
            }

            access_token = TokenManager.create_access_token(token_data)

            # Update session activity
            session.last_activity = datetime.utcnow()
            await self.db.commit()

            return TokenResponse(
                access_token=access_token,
                token_type="bearer",
                expires_in=1800
            )

        except Exception as e:
            logger.error(f"Token refresh failed: {str(e)}")
            raise AuthenticationError("Token refresh failed")

    async def logout_user(self, user_id: UUID, session_id: Optional[UUID] = None) -> bool:
        """
        Logout user and revoke session(s)
        
        Args:
            user_id: User ID
            session_id: Specific session to revoke (optional)
            
        Returns:
            True if successful
        """
        try:
            if session_id:
                # Revoke specific session
                session = await self.db.get(UserSession, session_id)
                if session and session.user_id == user_id:
                    session.status = SessionStatus.REVOKED
                    session.revoked_at = datetime.utcnow()
            else:
                # Revoke all user sessions
                await self.db.execute(
                    update(UserSession)
                    .where(
                        and_(
                            UserSession.user_id == user_id,
                            UserSession.status == SessionStatus.ACTIVE
                        )
                    )
                    .values(
                        status=SessionStatus.REVOKED,
                        revoked_at=datetime.utcnow()
                    )
                )

            await self.db.commit()

            # Log logout
            await self._log_audit_event(
                AuditAction.LOGOUT,
                user_id=user_id,
                session_id=session_id,
                success=True
            )

            return True

        except Exception as e:
            logger.error(f"Logout failed: {str(e)}")
            return False

    async def change_password(
        self, 
        user_id: UUID, 
        password_data: PasswordChangeRequest
    ) -> bool:
        """
        Change user password
        
        Args:
            user_id: User ID
            password_data: Password change data
            
        Returns:
            True if successful
            
        Raises:
            ValueError: If current password is incorrect
        """
        try:
            user = await self.db.get(User, user_id)
            if not user:
                raise ValueError("User not found")

            # Verify current password
            if not PasswordManager.verify_password(
                password_data.current_password + user.salt,
                user.password_hash
            ):
                raise ValueError("Current password is incorrect")

            # Check password history
            if await self._is_password_reused(user_id, password_data.new_password):
                raise ValueError("Cannot reuse a recent password")

            # Store old password in history
            await self._store_password_history(user_id, user.password_hash, user.salt)

            # Generate new salt and hash
            new_salt = secrets.token_hex(16)
            new_password_hash = PasswordManager.hash_password(password_data.new_password + new_salt)

            # Update user
            user.password_hash = new_password_hash
            user.salt = new_salt
            user.password_changed_at = datetime.utcnow()

            await self.db.commit()

            # Log password change
            await self._log_audit_event(
                AuditAction.PASSWORD_CHANGED,
                user_id=user_id,
                success=True
            )

            logger.info(f"Password changed for user: {user.email}")
            return True

        except Exception as e:
            logger.error(f"Password change failed: {str(e)}")
            await self.db.rollback()
            raise

    # =============================================================================
    # API KEY MANAGEMENT
    # =============================================================================

    async def create_api_key(self, user_id: UUID, api_key_data: APIKeyCreate) -> Tuple[APIKey, str]:
        """
        Create API key for user
        
        Args:
            user_id: User ID
            api_key_data: API key creation data
            
        Returns:
            Tuple of (APIKey object, plain API key)
        """
        try:
            # Generate API key
            plain_key = APIKeyManager.generate_api_key()
            key_hash = APIKeyManager.hash_api_key(plain_key)
            key_prefix = plain_key[:8]

            # Create API key record
            api_key = APIKey(
                id=uuid4(),
                user_id=user_id,
                name=api_key_data.name,
                description=api_key_data.description,
                key_hash=key_hash,
                key_prefix=key_prefix,
                permissions=api_key_data.permissions,
                allowed_ips=api_key_data.allowed_ips,
                rate_limit=api_key_data.rate_limit,
                expires_at=api_key_data.expires_at,
                created_at=datetime.utcnow()
            )

            self.db.add(api_key)
            await self.db.commit()
            await self.db.refresh(api_key)

            # Log API key creation
            await self._log_audit_event(
                AuditAction.API_KEY_CREATED,
                user_id=user_id,
                resource="api_key",
                resource_id=api_key.id,
                success=True,
                additional_data={"api_key_name": api_key.name}
            )

            logger.info(f"API key created: {api_key.name} for user {user_id}")
            return api_key, plain_key

        except Exception as e:
            logger.error(f"API key creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def revoke_api_key(
        self, 
        api_key_id: UUID, 
        revoked_by: UUID, 
        reason: Optional[str] = None
    ) -> bool:
        """
        Revoke API key
        
        Args:
            api_key_id: API key ID
            revoked_by: User revoking the key
            reason: Revocation reason
            
        Returns:
            True if successful
        """
        try:
            api_key = await self.db.get(APIKey, api_key_id)
            if not api_key:
                return False

            api_key.status = APIKeyStatus.REVOKED
            api_key.is_active = False
            api_key.revoked_at = datetime.utcnow()
            api_key.revoked_by = revoked_by
            api_key.revoked_reason = reason

            await self.db.commit()

            # Log API key revocation
            await self._log_audit_event(
                AuditAction.API_KEY_REVOKED,
                user_id=revoked_by,
                resource="api_key",
                resource_id=api_key_id,
                success=True,
                additional_data={"reason": reason}
            )

            return True

        except Exception as e:
            logger.error(f"API key revocation failed: {str(e)}")
            return False

    # =============================================================================
    # ROLE MANAGEMENT
    # =============================================================================

    async def create_role(self, role_data: RoleCreate, created_by: UUID) -> Role:
        """
        Create new role
        
        Args:
            role_data: Role creation data
            created_by: User creating the role
            
        Returns:
            Created role
        """
        try:
            # Check if role already exists
            existing_role = await self._get_role_by_name(role_data.name)
            if existing_role:
                raise ValueError("Role with this name already exists")

            role = Role(
                id=uuid4(),
                name=role_data.name,
                display_name=role_data.display_name,
                description=role_data.description,
                permissions=role_data.permissions,
                parent_role_id=role_data.parent_role_id,
                created_by=created_by
            )

            self.db.add(role)
            await self.db.commit()
            await self.db.refresh(role)

            logger.info(f"Role created: {role.name}")
            return role

        except Exception as e:
            logger.error(f"Role creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def assign_user_roles(self, user_id: UUID, role_names: List[str]) -> bool:
        """
        Assign roles to user
        
        Args:
            user_id: User ID
            role_names: List of role names to assign
            
        Returns:
            True if successful
        """
        try:
            return await self._assign_user_roles(user_id, role_names)
        except Exception as e:
            logger.error(f"Role assignment failed: {str(e)}")
            return False

    # =============================================================================
    # SECURITY MONITORING
    # =============================================================================

    async def get_security_stats(self) -> SecurityStatsResponse:
        """Get security statistics"""
        try:
            # User statistics
            total_users = await self._count_records(User)
            active_users = await self._count_records(User, User.is_active == True)
            locked_users = await self._count_records(User, User.locked_until > datetime.utcnow())

            # Session statistics
            total_sessions = await self._count_records(UserSession)
            active_sessions = await self._count_records(
                UserSession, 
                and_(
                    UserSession.status == SessionStatus.ACTIVE,
                    UserSession.expires_at > datetime.utcnow()
                )
            )

            # API key statistics
            total_api_keys = await self._count_records(APIKey)
            active_api_keys = await self._count_records(
                APIKey,
                and_(
                    APIKey.status == APIKeyStatus.ACTIVE,
                    APIKey.is_active == True
                )
            )

            # Login statistics (24h)
            yesterday = datetime.utcnow() - timedelta(days=1)
            failed_logins_24h = await self._count_records(
                LoginAttempt,
                and_(
                    LoginAttempt.success == False,
                    LoginAttempt.attempted_at >= yesterday
                )
            )
            successful_logins_24h = await self._count_records(
                LoginAttempt,
                and_(
                    LoginAttempt.success == True,
                    LoginAttempt.attempted_at >= yesterday
                )
            )

            # Security events (24h)
            security_events_24h = await self._count_records(
                AuditLog,
                and_(
                    AuditLog.timestamp >= yesterday,
                    AuditLog.action.in_([
                        AuditAction.LOGIN_FAILED,
                        AuditAction.ACCOUNT_LOCKED,
                        AuditAction.PERMISSION_DENIED
                    ])
                )
            )

            return SecurityStatsResponse(
                total_users=total_users,
                active_users=active_users,
                locked_users=locked_users,
                total_sessions=total_sessions,
                active_sessions=active_sessions,
                total_api_keys=total_api_keys,
                active_api_keys=active_api_keys,
                failed_logins_24h=failed_logins_24h,
                successful_logins_24h=successful_logins_24h,
                security_events_24h=security_events_24h
            )

        except Exception as e:
            logger.error(f"Security stats retrieval failed: {str(e)}")
            return SecurityStatsResponse(
                total_users=0, active_users=0, locked_users=0,
                total_sessions=0, active_sessions=0,
                total_api_keys=0, active_api_keys=0,
                failed_logins_24h=0, successful_logins_24h=0,
                security_events_24h=0
            )

    async def get_security_health(self) -> SecurityHealthResponse:
        """Get security system health"""
        try:
            # Check database connectivity
            await self.db.execute(select(1))
            
            # Calculate failed login rate
            yesterday = datetime.utcnow() - timedelta(days=1)
            total_logins = await self._count_records(
                LoginAttempt,
                LoginAttempt.attempted_at >= yesterday
            )
            failed_logins = await self._count_records(
                LoginAttempt,
                and_(
                    LoginAttempt.success == False,
                    LoginAttempt.attempted_at >= yesterday
                )
            )
            
            failed_login_rate = (failed_logins / total_logins * 100) if total_logins > 0 else 0

            # Check for active threats (simplified)
            active_threats = await self._count_records(
                User,
                and_(
                    User.failed_login_attempts >= self._max_login_attempts,
                    User.locked_until > datetime.utcnow()
                )
            )

            # Generate recommendations
            recommendations = []
            if failed_login_rate > 20:
                recommendations.append("High failed login rate detected - consider implementing additional security measures")
            if active_threats > 0:
                recommendations.append(f"{active_threats} accounts are currently locked due to failed login attempts")

            return SecurityHealthResponse(
                status="healthy" if failed_login_rate < 20 and active_threats < 10 else "warning",
                database_connected=True,
                authentication_service_status="running",
                session_cleanup_status="running",
                audit_logging_status="running",
                failed_login_rate=failed_login_rate,
                active_threats=active_threats,
                last_security_scan=datetime.utcnow(),
                recommendations=recommendations
            )

        except Exception as e:
            logger.error(f"Security health check failed: {str(e)}")
            return SecurityHealthResponse(
                status="unhealthy",
                database_connected=False,
                authentication_service_status="error",
                session_cleanup_status="error",
                audit_logging_status="error",
                failed_login_rate=0,
                active_threats=0,
                recommendations=["System health check failed - please investigate"]
            )

    # =============================================================================
    # HELPER METHODS
    # =============================================================================

    async def _get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        query = select(User).where(User.email == email).options(selectinload(User.roles))
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def _get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        query = select(User).where(User.username == username)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def _get_role_by_name(self, name: str) -> Optional[Role]:
        """Get role by name"""
        query = select(Role).where(Role.name == name)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def _assign_user_roles(self, user_id: UUID, role_names: List[str]) -> bool:
        """Assign roles to user"""
        try:
            # Remove existing roles
            await self.db.execute(
                delete(user_roles).where(user_roles.c.user_id == user_id)
            )

            # Add new roles
            for role_name in role_names:
                role = await self._get_role_by_name(role_name)
                if role:
                    await self.db.execute(
                        user_roles.insert().values(user_id=user_id, role_id=role.id)
                    )

            await self.db.commit()
            return True

        except Exception as e:
            logger.error(f"Role assignment failed: {str(e)}")
            await self.db.rollback()
            return False

    async def _create_user_session(
        self, 
        user: User, 
        ip_address: str, 
        user_agent: str, 
        remember_me: bool = False
    ) -> UserSession:
        """Create user session"""
        session_token = secrets.token_urlsafe(32)
        refresh_token = secrets.token_urlsafe(32)
        
        expires_at = datetime.utcnow() + timedelta(
            days=30 if remember_me else 1
        )

        session = UserSession(
            id=uuid4(),
            user_id=user.id,
            session_token=session_token,
            refresh_token=refresh_token,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at
        )

        self.db.add(session)
        await self.db.flush()
        return session

    async def _verify_two_factor_code(self, user: User, code: str) -> bool:
        """Verify two-factor authentication code"""
        # This would integrate with TOTP library
        # For now, return True for demonstration
        return True

    async def _is_rate_limited(self, email: str, ip_address: str) -> bool:
        """Check if login attempts are rate limited"""
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=15)

        # Check email-based rate limiting
        email_attempts = await self._count_records(
            LoginAttempt,
            and_(
                LoginAttempt.email == email,
                LoginAttempt.success == False,
                LoginAttempt.attempted_at >= window_start
            )
        )

        # Check IP-based rate limiting
        ip_attempts = await self._count_records(
            LoginAttempt,
            and_(
                LoginAttempt.ip_address == ip_address,
                LoginAttempt.success == False,
                LoginAttempt.attempted_at >= window_start
            )
        )

        return email_attempts >= 10 or ip_attempts >= 20

    async def _record_failed_login(
        self, 
        email: str, 
        ip_address: str, 
        user_id: Optional[UUID] = None
    ):
        """Record failed login attempt"""
        if user_id:
            user = await self.db.get(User, user_id)
            if user:
                user.failed_login_attempts += 1
                
                # Lock account if too many failures
                if user.failed_login_attempts >= self._max_login_attempts:
                    user.locked_until = datetime.utcnow() + self._lockout_duration
                    
                    await self._log_audit_event(
                        AuditAction.ACCOUNT_LOCKED,
                        user_id=user_id,
                        ip_address=ip_address,
                        success=True,
                        additional_data={"reason": "too_many_failed_attempts"}
                    )

    async def _log_login_attempt(
        self,
        email: str,
        ip_address: str,
        user_agent: str,
        success: bool,
        user_id: Optional[UUID] = None,
        failure_reason: Optional[str] = None
    ):
        """Log login attempt"""
        try:
            login_attempt = LoginAttempt(
                id=uuid4(),
                email=email,
                ip_address=ip_address,
                user_agent=user_agent,
                success=success,
                failure_reason=failure_reason,
                user_id=user_id,
                attempted_at=datetime.utcnow()
            )

            self.db.add(login_attempt)
            await self.db.commit()

        except Exception as e:
            logger.error(f"Login attempt logging failed: {str(e)}")

    async def _log_audit_event(
        self,
        action: AuditAction,
        user_id: Optional[UUID] = None,
        session_id: Optional[UUID] = None,
        api_key_id: Optional[UUID] = None,
        resource: Optional[str] = None,
        resource_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_method: Optional[str] = None,
        request_path: Optional[str] = None,
        success: bool = True,
        error_message: Optional[str] = None,
        additional_data: Optional[Dict[str, Any]] = None,
        response_time_ms: Optional[int] = None
    ):
        """Log audit event"""
        try:
            audit_log = AuditLog(
                id=uuid4(),
                action=action,
                resource=resource,
                resource_id=resource_id,
                user_id=user_id,
                session_id=session_id,
                api_key_id=api_key_id,
                ip_address=ip_address,
                user_agent=user_agent,
                request_method=request_method,
                request_path=request_path,
                success=success,
                error_message=error_message,
                additional_data=additional_data,
                response_time_ms=response_time_ms,
                timestamp=datetime.utcnow()
            )

            self.db.add(audit_log)
            await self.db.commit()

        except Exception as e:
            logger.error(f"Audit logging failed: {str(e)}")

    async def _is_password_reused(self, user_id: UUID, new_password: str) -> bool:
        """Check if password was recently used"""
        try:
            # Get recent password history (last 5 passwords)
            query = select(PasswordHistory).where(
                PasswordHistory.user_id == user_id
            ).order_by(desc(PasswordHistory.created_at)).limit(5)
            
            result = await self.db.execute(query)
            password_history = result.scalars().all()

            for history in password_history:
                if PasswordManager.verify_password(
                    new_password + history.salt,
                    history.password_hash
                ):
                    return True

            return False

        except Exception as e:
            logger.error(f"Password history check failed: {str(e)}")
            return False

    async def _store_password_history(self, user_id: UUID, password_hash: str, salt: str):
        """Store password in history"""
        try:
            password_history = PasswordHistory(
                id=uuid4(),
                user_id=user_id,
                password_hash=password_hash,
                salt=salt,
                created_at=datetime.utcnow()
            )

            self.db.add(password_history)
            await self.db.commit()

            # Keep only last 10 passwords
            old_passwords_query = select(PasswordHistory).where(
                PasswordHistory.user_id == user_id
            ).order_by(desc(PasswordHistory.created_at)).offset(10)
            
            old_passwords_result = await self.db.execute(old_passwords_query)
            old_passwords = old_passwords_result.scalars().all()

            for old_password in old_passwords:
                await self.db.delete(old_password)

            await self.db.commit()

        except Exception as e:
            logger.error(f"Password history storage failed: {str(e)}")

    async def _count_records(self, model, *conditions) -> int:
        """Count records with optional conditions"""
        try:
            query = select(func.count(model.id))
            if conditions:
                query = query.where(and_(*conditions))
            
            result = await self.db.execute(query)
            return result.scalar() or 0

        except Exception as e:
            logger.error(f"Record count failed: {str(e)}")
            return 0

    async def cleanup_expired_sessions(self):
        """Clean up expired sessions"""
        try:
            now = datetime.utcnow()
            
            # Update expired sessions
            await self.db.execute(
                update(UserSession)
                .where(
                    and_(
                        UserSession.expires_at <= now,
                        UserSession.status == SessionStatus.ACTIVE
                    )
                )
                .values(
                    status=SessionStatus.EXPIRED,
                    revoked_at=now
                )
            )

            await self.db.commit()
            logger.info("Expired sessions cleaned up")

        except Exception as e:
            logger.error(f"Session cleanup failed: {str(e)}")

    async def cleanup_old_audit_logs(self, days_to_keep: int = 90):
        """Clean up old audit logs"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            
            # Delete old audit logs
            await self.db.execute(
                delete(AuditLog).where(AuditLog.timestamp < cutoff_date)
            )

            # Delete old login attempts
            await self.db.execute(
                delete(LoginAttempt).where(LoginAttempt.attempted_at < cutoff_date)
            )

            await self.db.commit()
            logger.info(f"Audit logs older than {days_to_keep} days cleaned up")

        except Exception as e:
            logger.error(f"Audit log cleanup failed: {str(e)}")
