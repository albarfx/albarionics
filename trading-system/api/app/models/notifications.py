"""
Notification System Database Models

Comprehensive notification and alerting models providing:
- Multi-channel notification support (Email, SMS, Discord, Slack)
- Alert rules engine with flexible conditions
- Alert escalation and acknowledgment system
- Notification templates and customization
- Alert history and audit trail
"""

import enum
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, Numeric, JSON, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID, ENUM
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class NotificationChannel(str, enum.Enum):
    """Notification delivery channels"""
    EMAIL = "email"
    SMS = "sms"
    DISCORD = "discord"
    SLACK = "slack"
    WEBHOOK = "webhook"
    PUSH = "push"
    IN_APP = "in_app"


class AlertSeverity(str, enum.Enum):
    """Alert severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class AlertStatus(str, enum.Enum):
    """Alert processing status"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class AlertConditionType(str, enum.Enum):
    """Types of alert conditions"""
    THRESHOLD = "threshold"
    PERCENTAGE_CHANGE = "percentage_change"
    ABSOLUTE_CHANGE = "absolute_change"
    PATTERN_MATCH = "pattern_match"
    CUSTOM_EXPRESSION = "custom_expression"
    TIME_BASED = "time_based"


class AlertFrequency(str, enum.Enum):
    """Alert frequency settings"""
    IMMEDIATE = "immediate"
    ONCE_PER_MINUTE = "once_per_minute"
    ONCE_PER_5_MINUTES = "once_per_5_minutes"
    ONCE_PER_15_MINUTES = "once_per_15_minutes"
    ONCE_PER_HOUR = "once_per_hour"
    ONCE_PER_DAY = "once_per_day"
    CUSTOM = "custom"


class NotificationTemplate(Base):
    """
    Notification templates for different types of alerts
    
    Stores reusable templates for various notification scenarios
    with support for variable substitution and multi-channel formatting.
    """
    __tablename__ = "notification_templates"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(100), nullable=False, unique=True, index=True)
    description = Column(Text)
    template_type = Column(String(50), nullable=False, index=True)  # trade_alert, risk_alert, system_alert, etc.
    
    # Template content for different channels
    email_subject = Column(String(200))
    email_body_html = Column(Text)
    email_body_text = Column(Text)
    sms_message = Column(String(160))  # SMS character limit
    discord_message = Column(Text)
    slack_message = Column(Text)
    push_title = Column(String(100))
    push_body = Column(String(200))
    in_app_message = Column(Text)
    
    # Template variables and metadata
    variables = Column(JSON)  # List of available variables for substitution
    default_severity = Column(ENUM(AlertSeverity), default=AlertSeverity.MEDIUM)
    is_active = Column(Boolean, default=True, index=True)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by = Column(PostgreSQLUUID(as_uuid=True))
    
    # Relationships
    alert_rules = relationship("AlertRule", back_populates="template")
    notifications = relationship("Notification", back_populates="template")

    # Indexes
    __table_args__ = (
        Index('idx_notification_templates_type_active', 'template_type', 'is_active'),
        Index('idx_notification_templates_created', 'created_at'),
    )


class AlertRule(Base):
    """
    Alert rules engine for defining when and how alerts should be triggered
    
    Flexible rule system supporting various conditions, thresholds,
    and escalation policies for comprehensive alert management.
    """
    __tablename__ = "alert_rules"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text)
    
    # Rule configuration
    condition_type = Column(ENUM(AlertConditionType), nullable=False, index=True)
    condition_config = Column(JSON, nullable=False)  # Flexible condition configuration
    severity = Column(ENUM(AlertSeverity), nullable=False, default=AlertSeverity.MEDIUM, index=True)
    frequency = Column(ENUM(AlertFrequency), nullable=False, default=AlertFrequency.IMMEDIATE)
    
    # Target configuration
    target_type = Column(String(50), nullable=False, index=True)  # account, position, trade, system, etc.
    target_filters = Column(JSON)  # Filters for target selection
    
    # Notification configuration
    template_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("notification_templates.id"))
    channels = Column(JSON, nullable=False)  # List of notification channels
    recipients = Column(JSON, nullable=False)  # List of recipients per channel
    
    # Escalation configuration
    escalation_enabled = Column(Boolean, default=False)
    escalation_delay_minutes = Column(Integer, default=30)
    escalation_channels = Column(JSON)  # Escalation notification channels
    escalation_recipients = Column(JSON)  # Escalation recipients
    
    # Rule state
    is_active = Column(Boolean, default=True, index=True)
    last_triggered = Column(DateTime(timezone=True))
    trigger_count = Column(Integer, default=0)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by = Column(PostgreSQLUUID(as_uuid=True))
    
    # Relationships
    template = relationship("NotificationTemplate", back_populates="alert_rules")
    alerts = relationship("Alert", back_populates="rule")

    # Indexes
    __table_args__ = (
        Index('idx_alert_rules_active_severity', 'is_active', 'severity'),
        Index('idx_alert_rules_target_type', 'target_type'),
        Index('idx_alert_rules_last_triggered', 'last_triggered'),
    )


class Alert(Base):
    """
    Individual alert instances generated by alert rules
    
    Tracks the lifecycle of each alert from generation through
    resolution, including acknowledgment and escalation history.
    """
    __tablename__ = "alerts"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    rule_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("alert_rules.id"), nullable=False, index=True)
    
    # Alert details
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(ENUM(AlertSeverity), nullable=False, index=True)
    status = Column(ENUM(AlertStatus), nullable=False, default=AlertStatus.PENDING, index=True)
    
    # Context information
    target_type = Column(String(50), nullable=False, index=True)
    target_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    context_data = Column(JSON)  # Additional context for the alert
    
    # Alert metrics
    trigger_value = Column(Numeric(20, 8))  # The value that triggered the alert
    threshold_value = Column(Numeric(20, 8))  # The threshold that was breached
    
    # Lifecycle timestamps
    triggered_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    acknowledged_at = Column(DateTime(timezone=True))
    resolved_at = Column(DateTime(timezone=True))
    escalated_at = Column(DateTime(timezone=True))
    
    # User actions
    acknowledged_by = Column(PostgreSQLUUID(as_uuid=True))
    resolved_by = Column(PostgreSQLUUID(as_uuid=True))
    resolution_notes = Column(Text)
    
    # Relationships
    rule = relationship("AlertRule", back_populates="alerts")
    notifications = relationship("Notification", back_populates="alert")

    # Indexes
    __table_args__ = (
        Index('idx_alerts_status_severity', 'status', 'severity'),
        Index('idx_alerts_target', 'target_type', 'target_id'),
        Index('idx_alerts_triggered_at', 'triggered_at'),
        Index('idx_alerts_unresolved', 'status', 'triggered_at'),
    )


class Notification(Base):
    """
    Individual notification delivery records
    
    Tracks the delivery of notifications across different channels
    with delivery status, retry logic, and delivery confirmation.
    """
    __tablename__ = "notifications"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    alert_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("alerts.id"), nullable=False, index=True)
    template_id = Column(PostgreSQLUUID(as_uuid=True), ForeignKey("notification_templates.id"), index=True)
    
    # Delivery configuration
    channel = Column(ENUM(NotificationChannel), nullable=False, index=True)
    recipient = Column(String(200), nullable=False, index=True)  # Email, phone, webhook URL, etc.
    
    # Message content
    subject = Column(String(200))
    message = Column(Text, nullable=False)
    formatted_message = Column(Text)  # Channel-specific formatted message
    
    # Delivery tracking
    status = Column(ENUM(AlertStatus), nullable=False, default=AlertStatus.PENDING, index=True)
    attempts = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    
    # Delivery timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    sent_at = Column(DateTime(timezone=True))
    delivered_at = Column(DateTime(timezone=True))
    failed_at = Column(DateTime(timezone=True))
    next_retry_at = Column(DateTime(timezone=True))
    
    # Delivery details
    external_id = Column(String(100))  # External service message ID
    delivery_response = Column(JSON)  # Response from delivery service
    error_message = Column(Text)
    
    # Relationships
    alert = relationship("Alert", back_populates="notifications")
    template = relationship("NotificationTemplate", back_populates="notifications")

    # Indexes
    __table_args__ = (
        Index('idx_notifications_status_channel', 'status', 'channel'),
        Index('idx_notifications_recipient', 'recipient'),
        Index('idx_notifications_retry', 'status', 'next_retry_at'),
        Index('idx_notifications_created_at', 'created_at'),
    )


class NotificationChannelConfig(Base):
    """
    Notification channel configurations
    
    Stores configuration for different notification channels
    including API keys, endpoints, and channel-specific settings.
    """
    __tablename__ = "notification_channels"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(100), nullable=False, unique=True, index=True)
    channel_type = Column(ENUM(NotificationChannel), nullable=False, index=True)
    
    # Channel configuration
    config = Column(JSON, nullable=False)  # Channel-specific configuration
    credentials = Column(JSON)  # Encrypted credentials and API keys
    
    # Channel settings
    is_active = Column(Boolean, default=True, index=True)
    rate_limit_per_minute = Column(Integer, default=60)
    retry_delay_seconds = Column(Integer, default=300)  # 5 minutes
    
    # Health monitoring
    last_health_check = Column(DateTime(timezone=True))
    health_status = Column(String(20), default="unknown")  # healthy, degraded, unhealthy
    error_count_24h = Column(Integer, default=0)
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by = Column(PostgreSQLUUID(as_uuid=True))

    # Indexes
    __table_args__ = (
        Index('idx_notification_channels_type_active', 'channel_type', 'is_active'),
        Index('idx_notification_channels_health', 'health_status', 'last_health_check'),
    )


class NotificationPreference(Base):
    """
    User notification preferences
    
    Stores individual user preferences for notification delivery
    including channel preferences, quiet hours, and alert filtering.
    """
    __tablename__ = "notification_preferences"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PostgreSQLUUID(as_uuid=True), nullable=False, index=True)
    
    # Channel preferences
    preferred_channels = Column(JSON, nullable=False)  # Ordered list of preferred channels
    channel_addresses = Column(JSON, nullable=False)  # Address for each channel
    
    # Alert filtering
    minimum_severity = Column(ENUM(AlertSeverity), default=AlertSeverity.MEDIUM)
    alert_categories = Column(JSON)  # Categories of alerts to receive
    
    # Timing preferences
    quiet_hours_enabled = Column(Boolean, default=False)
    quiet_hours_start = Column(String(5))  # HH:MM format
    quiet_hours_end = Column(String(5))  # HH:MM format
    timezone = Column(String(50), default="UTC")
    
    # Emergency overrides
    emergency_override = Column(Boolean, default=True)  # Override quiet hours for emergency alerts
    emergency_channels = Column(JSON)  # Channels for emergency alerts
    
    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Indexes
    __table_args__ = (
        Index('idx_notification_preferences_user', 'user_id'),
        Index('idx_notification_preferences_severity', 'minimum_severity'),
    )


class NotificationLog(Base):
    """
    Comprehensive notification audit log
    
    Maintains a complete audit trail of all notification activities
    for compliance, debugging, and performance monitoring.
    """
    __tablename__ = "notification_logs"

    id = Column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Event details
    event_type = Column(String(50), nullable=False, index=True)  # rule_triggered, notification_sent, etc.
    event_data = Column(JSON, nullable=False)
    
    # Related entities
    alert_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    notification_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    rule_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    user_id = Column(PostgreSQLUUID(as_uuid=True), index=True)
    
    # Performance metrics
    processing_time_ms = Column(Integer)
    delivery_time_ms = Column(Integer)
    
    # Timestamp
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Indexes
    __table_args__ = (
        Index('idx_notification_logs_event_type', 'event_type', 'timestamp'),
        Index('idx_notification_logs_alert', 'alert_id'),
        Index('idx_notification_logs_timestamp', 'timestamp'),
    )
