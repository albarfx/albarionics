"""
Notification System Pydantic Schemas

Comprehensive schemas for notification and alerting system providing:
- Multi-channel notification validation
- Alert rules engine schemas
- Template management schemas
- Notification delivery tracking
- User preference management
"""

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any, Union, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator
from enum import Enum

from app.models.notifications import (
    NotificationChannel as NotificationChannelEnum,
    AlertSeverity, AlertStatus, AlertConditionType, AlertFrequency
)

# Generic type for paginated responses
T = TypeVar('T')

# Common enums and types
class NotificationStatus(str, Enum):
    """Notification delivery status"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    QUEUED = "queued"

# Alias for consistency
NotificationChannel = NotificationChannelEnum


# Base schemas for common patterns
class TimestampMixin(BaseModel):
    """Mixin for timestamp fields"""
    created_at: datetime
    updated_at: Optional[datetime] = None


class AuditMixin(TimestampMixin):
    """Mixin for audit fields"""
    created_by: Optional[UUID] = None


# Notification Template Schemas
class NotificationTemplateBase(BaseModel):
    """Base schema for notification templates"""
    name: str = Field(..., min_length=1, max_length=100, description="Template name")
    description: Optional[str] = Field(None, description="Template description")
    template_type: str = Field(..., min_length=1, max_length=50, description="Template type")
    
    # Template content for different channels
    email_subject: Optional[str] = Field(None, max_length=200, description="Email subject template")
    email_body_html: Optional[str] = Field(None, description="HTML email body template")
    email_body_text: Optional[str] = Field(None, description="Plain text email body template")
    sms_message: Optional[str] = Field(None, max_length=160, description="SMS message template")
    discord_message: Optional[str] = Field(None, description="Discord message template")
    slack_message: Optional[str] = Field(None, description="Slack message template")
    push_title: Optional[str] = Field(None, max_length=100, description="Push notification title")
    push_body: Optional[str] = Field(None, max_length=200, description="Push notification body")
    in_app_message: Optional[str] = Field(None, description="In-app message template")
    
    # Template metadata
    variables: Optional[List[str]] = Field(default_factory=list, description="Available template variables")
    default_severity: AlertSeverity = Field(AlertSeverity.MEDIUM, description="Default alert severity")
    is_active: bool = Field(True, description="Whether template is active")

    @field_validator('variables')
    @classmethod
    def validate_variables(cls, v):
        """Validate template variables"""
        if v is None:
            return []
        # Ensure all variables are strings and follow naming convention
        for var in v:
            if not isinstance(var, str) or not var.replace('_', '').isalnum():
                raise ValueError(f"Invalid variable name: {var}")
        return v

    @model_validator(mode='after')
    def validate_template_content(self):
        """Ensure at least one template content is provided"""
        content_fields = [
            'email_subject', 'email_body_html', 'email_body_text',
            'sms_message', 'discord_message', 'slack_message',
            'push_title', 'push_body', 'in_app_message'
        ]
        
        if not any(getattr(self, field) for field in content_fields):
            raise ValueError("At least one template content field must be provided")
        
        return self


class NotificationTemplateCreate(NotificationTemplateBase):
    """Schema for creating notification templates"""
    pass


class NotificationTemplateUpdate(BaseModel):
    """Schema for updating notification templates"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    template_type: Optional[str] = Field(None, min_length=1, max_length=50)
    
    email_subject: Optional[str] = Field(None, max_length=200)
    email_body_html: Optional[str] = None
    email_body_text: Optional[str] = None
    sms_message: Optional[str] = Field(None, max_length=160)
    discord_message: Optional[str] = None
    slack_message: Optional[str] = None
    push_title: Optional[str] = Field(None, max_length=100)
    push_body: Optional[str] = Field(None, max_length=200)
    in_app_message: Optional[str] = None
    
    variables: Optional[List[str]] = None
    default_severity: Optional[AlertSeverity] = None
    is_active: Optional[bool] = None


class NotificationTemplateResponse(NotificationTemplateBase, AuditMixin):
    """Schema for notification template responses"""
    id: UUID
    
    class Config:
        from_attributes = True


# Alert Rule Schemas
class AlertConditionConfig(BaseModel):
    """Configuration for alert conditions"""
    # Threshold conditions
    threshold_value: Optional[Decimal] = Field(None, description="Threshold value for comparison")
    comparison_operator: Optional[str] = Field(None, pattern="^(gt|gte|lt|lte|eq|ne)$", description="Comparison operator")
    
    # Percentage change conditions
    percentage_threshold: Optional[Decimal] = Field(None, ge=-100, le=1000, description="Percentage change threshold")
    time_window_minutes: Optional[int] = Field(None, ge=1, le=1440, description="Time window in minutes")
    
    # Pattern matching
    pattern: Optional[str] = Field(None, description="Pattern to match")
    pattern_type: Optional[str] = Field(None, pattern="^(regex|glob|exact)$", description="Pattern type")
    
    # Custom expression
    expression: Optional[str] = Field(None, description="Custom expression for evaluation")
    
    # Time-based conditions
    schedule: Optional[str] = Field(None, description="Cron-like schedule expression")
    
    @field_validator('comparison_operator')
    @classmethod
    def validate_comparison_operator(cls, v):
        """Validate comparison operator"""
        valid_operators = ['gt', 'gte', 'lt', 'lte', 'eq', 'ne']
        if v and v not in valid_operators:
            raise ValueError(f"Invalid comparison operator. Must be one of: {valid_operators}")
        return v


class AlertRuleBase(BaseModel):
    """Base schema for alert rules"""
    name: str = Field(..., min_length=1, max_length=100, description="Rule name")
    description: Optional[str] = Field(None, description="Rule description")
    
    # Rule configuration
    condition_type: AlertConditionType = Field(..., description="Type of alert condition")
    condition_config: AlertConditionConfig = Field(..., description="Condition configuration")
    severity: AlertSeverity = Field(AlertSeverity.MEDIUM, description="Alert severity")
    frequency: AlertFrequency = Field(AlertFrequency.IMMEDIATE, description="Alert frequency")
    
    # Target configuration
    target_type: str = Field(..., min_length=1, max_length=50, description="Target type")
    target_filters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Target filters")
    
    # Notification configuration
    template_id: Optional[UUID] = Field(None, description="Notification template ID")
    channels: List[NotificationChannelEnum] = Field(..., min_items=1, description="Notification channels")
    recipients: Dict[str, List[str]] = Field(..., description="Recipients per channel")
    
    # Escalation configuration
    escalation_enabled: bool = Field(False, description="Enable escalation")
    escalation_delay_minutes: int = Field(30, ge=1, le=1440, description="Escalation delay in minutes")
    escalation_channels: Optional[List[NotificationChannelEnum]] = Field(default_factory=list, description="Escalation channels")
    escalation_recipients: Optional[Dict[str, List[str]]] = Field(default_factory=dict, description="Escalation recipients")
    
    is_active: bool = Field(True, description="Whether rule is active")

    @model_validator(mode='after')
    def validate_recipients_and_escalation(self):
        """Validate recipients match channels and escalation recipients if escalation is enabled"""
        # Validate recipients match channels
        for channel in self.channels:
            if channel.value not in self.recipients:
                raise ValueError(f"Recipients must be provided for channel: {channel.value}")
            if not self.recipients[channel.value]:
                raise ValueError(f"At least one recipient required for channel: {channel.value}")
        
        # Validate escalation recipients if escalation is enabled
        if self.escalation_enabled and self.escalation_recipients:
            for channel in self.escalation_channels or []:
                if channel.value not in self.escalation_recipients:
                    raise ValueError(f"Escalation recipients must be provided for channel: {channel.value}")
        
        return self


class AlertRuleCreate(AlertRuleBase):
    """Schema for creating alert rules"""
    pass


class AlertRuleUpdate(BaseModel):
    """Schema for updating alert rules"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    
    condition_type: Optional[AlertConditionType] = None
    condition_config: Optional[AlertConditionConfig] = None
    severity: Optional[AlertSeverity] = None
    frequency: Optional[AlertFrequency] = None
    
    target_type: Optional[str] = Field(None, min_length=1, max_length=50)
    target_filters: Optional[Dict[str, Any]] = None
    
    template_id: Optional[UUID] = None
    channels: Optional[List[NotificationChannelEnum]] = None
    recipients: Optional[Dict[str, List[str]]] = None
    
    escalation_enabled: Optional[bool] = None
    escalation_delay_minutes: Optional[int] = Field(None, ge=1, le=1440)
    escalation_channels: Optional[List[NotificationChannelEnum]] = None
    escalation_recipients: Optional[Dict[str, List[str]]] = None
    
    is_active: Optional[bool] = None


class AlertRuleResponse(AlertRuleBase, AuditMixin):
    """Schema for alert rule responses"""
    id: UUID
    last_triggered: Optional[datetime] = None
    trigger_count: int = 0
    
    class Config:
        from_attributes = True


# Alert Schemas
class AlertBase(BaseModel):
    """Base schema for alerts"""
    title: str = Field(..., min_length=1, max_length=200, description="Alert title")
    message: str = Field(..., min_length=1, description="Alert message")
    severity: AlertSeverity = Field(..., description="Alert severity")
    
    # Context information
    target_type: str = Field(..., min_length=1, max_length=50, description="Target type")
    target_id: Optional[UUID] = Field(None, description="Target ID")
    context_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context")
    
    # Alert metrics
    trigger_value: Optional[Decimal] = Field(None, description="Value that triggered the alert")
    threshold_value: Optional[Decimal] = Field(None, description="Threshold that was breached")


class AlertCreate(AlertBase):
    """Schema for creating alerts"""
    rule_id: UUID = Field(..., description="Alert rule ID")


class AlertUpdate(BaseModel):
    """Schema for updating alerts"""
    status: Optional[AlertStatus] = None
    resolution_notes: Optional[str] = None


class AlertResponse(AlertBase):
    """Schema for alert responses"""
    id: UUID
    rule_id: UUID
    status: AlertStatus
    
    # Lifecycle timestamps
    triggered_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    escalated_at: Optional[datetime] = None
    
    # User actions
    acknowledged_by: Optional[UUID] = None
    resolved_by: Optional[UUID] = None
    resolution_notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class AlertAcknowledge(BaseModel):
    """Schema for acknowledging alerts"""
    acknowledged_by: UUID = Field(..., description="User acknowledging the alert")
    notes: Optional[str] = Field(None, description="Acknowledgment notes")


class AlertResolve(BaseModel):
    """Schema for resolving alerts"""
    resolved_by: UUID = Field(..., description="User resolving the alert")
    resolution_notes: Optional[str] = Field(None, description="Resolution notes")


# Notification Schemas
class NotificationBase(BaseModel):
    """Base schema for notifications"""
    channel: NotificationChannelEnum = Field(..., description="Notification channel")
    recipient: str = Field(..., min_length=1, max_length=200, description="Recipient address")
    
    subject: Optional[str] = Field(None, max_length=200, description="Message subject")
    message: str = Field(..., min_length=1, description="Message content")
    formatted_message: Optional[str] = Field(None, description="Channel-formatted message")


class NotificationCreate(NotificationBase):
    """Schema for creating notifications"""
    alert_id: UUID = Field(..., description="Alert ID")
    template_id: Optional[UUID] = Field(None, description="Template ID")


class NotificationResponse(NotificationBase):
    """Schema for notification responses"""
    id: UUID
    alert_id: UUID
    template_id: Optional[UUID] = None
    
    # Delivery tracking
    status: AlertStatus
    attempts: int = 0
    max_attempts: int = 3
    
    # Delivery timestamps
    created_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    next_retry_at: Optional[datetime] = None
    
    # Delivery details
    external_id: Optional[str] = None
    delivery_response: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True


# Notification Channel Configuration Schemas
class NotificationChannelConfig(BaseModel):
    """Base configuration for notification channels"""
    # Email configuration
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = Field(None, ge=1, le=65535)
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_use_tls: Optional[bool] = True
    from_email: Optional[str] = None
    from_name: Optional[str] = None
    
    # SMS configuration
    sms_provider: Optional[str] = None  # twilio, aws_sns, etc.
    sms_api_key: Optional[str] = None
    sms_api_secret: Optional[str] = None
    sms_from_number: Optional[str] = None
    
    # Discord configuration
    discord_webhook_url: Optional[str] = None
    discord_bot_token: Optional[str] = None
    discord_channel_id: Optional[str] = None
    
    # Slack configuration
    slack_webhook_url: Optional[str] = None
    slack_bot_token: Optional[str] = None
    slack_channel: Optional[str] = None
    
    # Webhook configuration
    webhook_url: Optional[str] = None
    webhook_method: Optional[str] = Field("POST", pattern="^(GET|POST|PUT|PATCH)$")
    webhook_headers: Optional[Dict[str, str]] = Field(default_factory=dict)
    webhook_auth_type: Optional[str] = Field(None, pattern="^(none|basic|bearer|api_key)$")
    webhook_auth_value: Optional[str] = None
    
    # Push notification configuration
    firebase_server_key: Optional[str] = None
    firebase_project_id: Optional[str] = None
    apns_key_id: Optional[str] = None
    apns_team_id: Optional[str] = None
    apns_bundle_id: Optional[str] = None


class NotificationChannelBase(BaseModel):
    """Base schema for notification channels"""
    name: str = Field(..., min_length=1, max_length=100, description="Channel name")
    channel_type: NotificationChannelEnum = Field(..., description="Channel type")
    config: NotificationChannelConfig = Field(..., description="Channel configuration")
    
    is_active: bool = Field(True, description="Whether channel is active")
    rate_limit_per_minute: int = Field(60, ge=1, le=1000, description="Rate limit per minute")
    retry_delay_seconds: int = Field(300, ge=1, le=3600, description="Retry delay in seconds")


class NotificationChannelCreate(NotificationChannelBase):
    """Schema for creating notification channels"""
    pass


class NotificationChannelUpdate(BaseModel):
    """Schema for updating notification channels"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    config: Optional[NotificationChannelConfig] = None
    is_active: Optional[bool] = None
    rate_limit_per_minute: Optional[int] = Field(None, ge=1, le=1000)
    retry_delay_seconds: Optional[int] = Field(None, ge=1, le=3600)


class NotificationChannelResponse(NotificationChannelBase, AuditMixin):
    """Schema for notification channel responses"""
    id: UUID
    
    # Health monitoring
    last_health_check: Optional[datetime] = None
    health_status: str = "unknown"
    error_count_24h: int = 0
    
    class Config:
        from_attributes = True


# User Preference Schemas
class NotificationPreferenceBase(BaseModel):
    """Base schema for notification preferences"""
    user_id: UUID = Field(..., description="User ID")
    
    # Channel preferences
    preferred_channels: List[NotificationChannelEnum] = Field(..., min_items=1, description="Preferred channels")
    channel_addresses: Dict[str, str] = Field(..., description="Channel addresses")
    
    # Alert filtering
    minimum_severity: AlertSeverity = Field(AlertSeverity.MEDIUM, description="Minimum alert severity")
    alert_categories: Optional[List[str]] = Field(default_factory=list, description="Alert categories to receive")
    
    # Timing preferences
    quiet_hours_enabled: bool = Field(False, description="Enable quiet hours")
    quiet_hours_start: Optional[str] = Field(None, pattern="^([01]?[0-9]|2[0-3]):[0-5][0-9]$", description="Quiet hours start (HH:MM)")
    quiet_hours_end: Optional[str] = Field(None, pattern="^([01]?[0-9]|2[0-3]):[0-5][0-9]$", description="Quiet hours end (HH:MM)")
    timezone: str = Field("UTC", description="User timezone")
    
    # Emergency overrides
    emergency_override: bool = Field(True, description="Override quiet hours for emergency alerts")
    emergency_channels: Optional[List[NotificationChannelEnum]] = Field(default_factory=list, description="Emergency channels")

    @model_validator(mode='after')
    def validate_channel_addresses_and_quiet_hours(self):
        """Validate channel addresses match preferred channels and quiet hours configuration"""
        # Validate channel addresses match preferred channels
        for channel in self.preferred_channels:
            if channel.value not in self.channel_addresses:
                raise ValueError(f"Address must be provided for channel: {channel.value}")
        
        # Validate quiet hours configuration
        if self.quiet_hours_enabled:
            if not self.quiet_hours_start or not self.quiet_hours_end:
                raise ValueError("Quiet hours start and end times are required when quiet hours are enabled")
        
        return self


class NotificationPreferenceCreate(NotificationPreferenceBase):
    """Schema for creating notification preferences"""
    pass


class NotificationPreferenceUpdate(BaseModel):
    """Schema for updating notification preferences"""
    preferred_channels: Optional[List[NotificationChannelEnum]] = None
    channel_addresses: Optional[Dict[str, str]] = None
    minimum_severity: Optional[AlertSeverity] = None
    alert_categories: Optional[List[str]] = None
    quiet_hours_enabled: Optional[bool] = None
    quiet_hours_start: Optional[str] = Field(None, pattern="^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    quiet_hours_end: Optional[str] = Field(None, pattern="^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    timezone: Optional[str] = None
    emergency_override: Optional[bool] = None
    emergency_channels: Optional[List[NotificationChannelEnum]] = None


class NotificationPreferenceResponse(NotificationPreferenceBase, TimestampMixin):
    """Schema for notification preference responses"""
    id: UUID
    
    class Config:
        from_attributes = True


# Dashboard and Reporting Schemas
class NotificationDashboard(BaseModel):
    """Comprehensive notification dashboard data"""
    # Alert statistics
    total_alerts: int = 0
    active_alerts: int = 0
    acknowledged_alerts: int = 0
    resolved_alerts: int = 0
    escalated_alerts: int = 0
    
    # Alerts by severity
    alerts_by_severity: Dict[str, int] = Field(default_factory=dict)
    
    # Recent alerts
    recent_alerts: List[AlertResponse] = Field(default_factory=list)
    
    # Notification statistics
    total_notifications: int = 0
    successful_notifications: int = 0
    failed_notifications: int = 0
    pending_notifications: int = 0
    
    # Notifications by channel
    notifications_by_channel: Dict[str, int] = Field(default_factory=dict)
    
    # Channel health
    channel_health: Dict[str, str] = Field(default_factory=dict)
    
    # Performance metrics
    average_delivery_time_ms: Optional[int] = None
    delivery_success_rate: Optional[float] = None
    
    # Timestamp
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class NotificationReport(BaseModel):
    """Comprehensive notification system report"""
    # Report metadata
    report_id: UUID = Field(default_factory=lambda: UUID('00000000-0000-0000-0000-000000000000'))
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    period_start: datetime
    period_end: datetime
    
    # Alert statistics
    alert_summary: Dict[str, Any] = Field(default_factory=dict)
    alert_trends: List[Dict[str, Any]] = Field(default_factory=list)
    top_alert_rules: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Notification statistics
    notification_summary: Dict[str, Any] = Field(default_factory=dict)
    delivery_performance: Dict[str, Any] = Field(default_factory=dict)
    channel_performance: Dict[str, Any] = Field(default_factory=dict)
    
    # System health
    system_health: Dict[str, Any] = Field(default_factory=dict)
    error_analysis: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Recommendations
    recommendations: List[str] = Field(default_factory=list)


class NotificationHealthResponse(BaseModel):
    """Notification system health status"""
    status: str = "healthy"  # healthy, degraded, unhealthy
    database_connected: bool = True
    
    # Service statistics
    total_alert_rules: int = 0
    active_alert_rules: int = 0
    total_templates: int = 0
    active_templates: int = 0
    total_channels: int = 0
    healthy_channels: int = 0
    
    # Performance metrics
    average_alert_processing_time_ms: Optional[int] = None
    average_notification_delivery_time_ms: Optional[int] = None
    notification_success_rate_24h: Optional[float] = None
    
    # System status
    alert_engine_status: str = "running"
    notification_queue_size: int = 0
    failed_notifications_24h: int = 0
    
    # Timestamps
    last_health_check: datetime = Field(default_factory=datetime.utcnow)
    uptime_seconds: int = 0


# Batch Processing Schemas
class BatchNotificationRequest(BaseModel):
    """Request for batch notification processing"""
    alert_ids: List[UUID] = Field(..., min_items=1, max_items=1000, description="Alert IDs to process")
    channels: Optional[List[NotificationChannelEnum]] = Field(None, description="Specific channels to use")
    priority: bool = Field(False, description="High priority processing")


class BatchNotificationStatus(BaseModel):
    """Status of batch notification processing"""
    batch_id: UUID
    status: str = "processing"  # processing, completed, failed, partial
    total_alerts: int
    processed_alerts: int
    successful_notifications: int
    failed_notifications: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    estimated_completion: Optional[datetime] = None
    errors: List[str] = Field(default_factory=list)


# Common Pagination Schema
class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response schema"""
    items: List[T] = Field(..., description="List of items")
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    size: int = Field(..., description="Number of items per page")
    pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_prev: bool = Field(..., description="Whether there is a previous page")
