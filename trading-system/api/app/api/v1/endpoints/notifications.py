"""
Notification & Alerting System API Endpoints

This module provides comprehensive REST API endpoints for the notification and alerting system,
including template management, alert rules, notification delivery, and system monitoring.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query, Path
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.notification_service import NotificationService
from app.schemas.notifications import (
    # Template schemas
    NotificationTemplateCreate,
    NotificationTemplateUpdate,
    NotificationTemplateResponse,
    
    # Alert Rule schemas
    AlertRuleCreate,
    AlertRuleUpdate,
    AlertRuleResponse,
    
    # Alert schemas
    AlertCreate,
    AlertUpdate,
    AlertResponse,
    AlertAcknowledge,
    AlertResolve,
    
    # Notification schemas
    NotificationCreate,
    NotificationResponse,
    BatchNotificationRequest,
    BatchNotificationStatus,
    
    # Channel & Preference schemas
    NotificationChannelCreate,
    NotificationChannelUpdate,
    NotificationChannelResponse,
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
    NotificationPreferenceResponse,
    
    # Dashboard & Reporting schemas
    NotificationDashboard,
    NotificationReport,
    NotificationHealthResponse,
    
    # Common schemas
    PaginatedResponse,
    NotificationStatus,
    AlertSeverity,
    AlertStatus,
    NotificationChannel
)
from app.models.notifications import (
    NotificationTemplate,
    AlertRule,
    Alert,
    Notification,
    NotificationChannelConfig,
    NotificationPreference
)

router = APIRouter()

def get_notification_service(db: Session = Depends(get_db)) -> NotificationService:
    """Get notification service instance."""
    return NotificationService(db)

# =============================================================================
# NOTIFICATION TEMPLATE ENDPOINTS
# =============================================================================

@router.post("/templates", response_model=NotificationTemplateResponse, status_code=201)
async def create_notification_template(
    template_data: NotificationTemplateCreate,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Create a new notification template.
    
    Templates define the structure and content for notifications across different channels.
    Supports Jinja2 templating with variable substitution.
    """
    try:
        template = await service.create_template(template_data)
        return template
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create template: {str(e)}")

@router.get("/templates", response_model=PaginatedResponse[NotificationTemplateResponse])
async def get_notification_templates(
    skip: int = Query(0, ge=0, description="Number of templates to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of templates to return"),
    channel: Optional[NotificationChannel] = Query(None, description="Filter by notification channel"),
    active_only: bool = Query(True, description="Return only active templates"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get notification templates with pagination and filtering.
    
    Supports filtering by channel type and active status.
    """
    try:
        templates = await service.get_templates(
            skip=skip,
            limit=limit,
            channel=channel,
            active_only=active_only
        )
        return templates
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve templates: {str(e)}")

@router.get("/templates/{template_id}", response_model=NotificationTemplateResponse)
async def get_notification_template(
    template_id: UUID = Path(..., description="Template ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get a specific notification template by ID."""
    try:
        template = await service.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        return template
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve template: {str(e)}")

@router.put("/templates/{template_id}", response_model=NotificationTemplateResponse)
async def update_notification_template(
    template_data: NotificationTemplateUpdate,
    template_id: UUID = Path(..., description="Template ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Update an existing notification template."""
    try:
        template = await service.update_template(template_id, template_data)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        return template
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update template: {str(e)}")

@router.delete("/templates/{template_id}", status_code=204)
async def delete_notification_template(
    template_id: UUID = Path(..., description="Template ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Delete a notification template (soft delete)."""
    try:
        success = await service.delete_template(template_id)
        if not success:
            raise HTTPException(status_code=404, detail="Template not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete template: {str(e)}")

@router.post("/templates/{template_id}/test", response_model=Dict[str, Any])
async def test_notification_template(
    test_data: Dict[str, Any],
    template_id: UUID = Path(..., description="Template ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Test a notification template with sample data.
    
    Renders the template with provided test data to verify formatting and variables.
    """
    try:
        result = await service.test_template(template_id, test_data)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test template: {str(e)}")

# =============================================================================
# ALERT RULE ENDPOINTS
# =============================================================================

@router.post("/alert-rules", response_model=AlertRuleResponse, status_code=201)
async def create_alert_rule(
    rule_data: AlertRuleCreate,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Create a new alert rule.
    
    Alert rules define conditions that trigger notifications when met.
    Supports various condition types including thresholds, percentage changes, and custom expressions.
    """
    try:
        rule = await service.create_alert_rule(rule_data)
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create alert rule: {str(e)}")

@router.get("/alert-rules", response_model=PaginatedResponse[AlertRuleResponse])
async def get_alert_rules(
    skip: int = Query(0, ge=0, description="Number of rules to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of rules to return"),
    severity: Optional[AlertSeverity] = Query(None, description="Filter by alert severity"),
    active_only: bool = Query(True, description="Return only active rules"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get alert rules with pagination and filtering.
    
    Supports filtering by severity level and active status.
    """
    try:
        rules = await service.get_alert_rules(
            skip=skip,
            limit=limit,
            severity=severity,
            active_only=active_only
        )
        return rules
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve alert rules: {str(e)}")

@router.get("/alert-rules/{rule_id}", response_model=AlertRuleResponse)
async def get_alert_rule(
    rule_id: UUID = Path(..., description="Alert rule ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get a specific alert rule by ID."""
    try:
        rule = await service.get_alert_rule(rule_id)
        if not rule:
            raise HTTPException(status_code=404, detail="Alert rule not found")
        return rule
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve alert rule: {str(e)}")

@router.put("/alert-rules/{rule_id}", response_model=AlertRuleResponse)
async def update_alert_rule(
    rule_data: AlertRuleUpdate,
    rule_id: UUID = Path(..., description="Alert rule ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Update an existing alert rule."""
    try:
        rule = await service.update_alert_rule(rule_id, rule_data)
        if not rule:
            raise HTTPException(status_code=404, detail="Alert rule not found")
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update alert rule: {str(e)}")

@router.delete("/alert-rules/{rule_id}", status_code=204)
async def delete_alert_rule(
    rule_id: UUID = Path(..., description="Alert rule ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Delete an alert rule (soft delete)."""
    try:
        success = await service.delete_alert_rule(rule_id)
        if not success:
            raise HTTPException(status_code=404, detail="Alert rule not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete alert rule: {str(e)}")

@router.post("/alert-rules/evaluate", response_model=List[AlertResponse])
async def evaluate_alert_rules(
    background_tasks: BackgroundTasks,
    force_evaluation: bool = Query(False, description="Force evaluation of all rules"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Evaluate all active alert rules against current market conditions.
    
    This endpoint triggers the alert evaluation process and returns any new alerts generated.
    Can be run as a background task for performance.
    """
    try:
        if force_evaluation:
            # Run evaluation in background for performance
            background_tasks.add_task(service.evaluate_alert_rules)
            return {"message": "Alert rule evaluation started in background"}
        else:
            alerts = await service.evaluate_alert_rules()
            return alerts
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to evaluate alert rules: {str(e)}")

# =============================================================================
# ALERT MANAGEMENT ENDPOINTS
# =============================================================================

@router.get("/alerts", response_model=PaginatedResponse[AlertResponse])
async def get_alerts(
    skip: int = Query(0, ge=0, description="Number of alerts to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of alerts to return"),
    severity: Optional[AlertSeverity] = Query(None, description="Filter by alert severity"),
    status: Optional[AlertStatus] = Query(None, description="Filter by alert status"),
    rule_id: Optional[UUID] = Query(None, description="Filter by alert rule ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get alerts with pagination and filtering.
    
    Supports filtering by severity, status, and associated rule.
    """
    try:
        alerts = await service.get_alerts(
            skip=skip,
            limit=limit,
            severity=severity,
            status=status,
            rule_id=rule_id
        )
        return alerts
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve alerts: {str(e)}")

@router.get("/alerts/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: UUID = Path(..., description="Alert ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get a specific alert by ID."""
    try:
        alert = await service.get_alert(alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        return alert
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve alert: {str(e)}")

@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    ack_data: AlertAcknowledge,
    alert_id: UUID = Path(..., description="Alert ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Acknowledge an alert.
    
    Acknowledging an alert stops escalation and marks it as being handled.
    """
    try:
        alert = await service.acknowledge_alert(alert_id, ack_data.acknowledged_by, ack_data.notes)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        return alert
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to acknowledge alert: {str(e)}")

@router.post("/alerts/{alert_id}/resolve", response_model=AlertResponse)
async def resolve_alert(
    resolve_data: AlertResolve,
    alert_id: UUID = Path(..., description="Alert ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Resolve an alert.
    
    Resolving an alert marks it as completed and stops all notifications.
    """
    try:
        alert = await service.resolve_alert(alert_id, resolve_data.resolved_by, resolve_data.resolution_notes)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        return alert
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to resolve alert: {str(e)}")

@router.post("/alerts/{alert_id}/snooze", response_model=AlertResponse)
async def snooze_alert(
    alert_id: UUID = Path(..., description="Alert ID"),
    snooze_minutes: int = Query(..., ge=1, le=1440, description="Minutes to snooze (max 24 hours)"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Snooze an alert for a specified duration.
    
    Snoozing temporarily stops notifications for the specified time period.
    """
    try:
        alert = await service.snooze_alert(alert_id, snooze_minutes)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        return alert
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to snooze alert: {str(e)}")

# =============================================================================
# NOTIFICATION DELIVERY ENDPOINTS
# =============================================================================

@router.post("/send", response_model=NotificationResponse, status_code=201)
async def send_notification(
    notification_data: NotificationCreate,
    background_tasks: BackgroundTasks,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Send a single notification.
    
    Supports all configured notification channels with template rendering and variable substitution.
    """
    try:
        # Send notification in background for better performance
        background_tasks.add_task(service.send_notification, notification_data)
        return {"message": "Notification queued for delivery", "status": "queued"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send notification: {str(e)}")

@router.post("/send/batch", response_model=BatchNotificationStatus)
async def send_batch_notifications(
    batch_data: BatchNotificationRequest,
    background_tasks: BackgroundTasks,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Send multiple notifications in batch.
    
    Efficiently processes multiple notifications with batch optimization and error handling.
    """
    try:
        # Process batch in background
        background_tasks.add_task(service.send_batch_notifications, batch_data.alert_ids)
        return BatchNotificationStatus(
            batch_id=batch_data.batch_id if hasattr(batch_data, 'batch_id') else UUID('00000000-0000-0000-0000-000000000000'),
            total_alerts=len(batch_data.alert_ids),
            processed_alerts=0,
            successful_notifications=0,
            failed_notifications=0,
            started_at=datetime.utcnow(),
            status="processing"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send batch notifications: {str(e)}")

@router.get("/notifications", response_model=PaginatedResponse[NotificationResponse])
async def get_notifications(
    skip: int = Query(0, ge=0, description="Number of notifications to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of notifications to return"),
    channel: Optional[NotificationChannel] = Query(None, description="Filter by notification channel"),
    status: Optional[NotificationStatus] = Query(None, description="Filter by notification status"),
    recipient: Optional[str] = Query(None, description="Filter by recipient"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get notifications with pagination and filtering.
    
    Supports filtering by channel, status, and recipient.
    """
    try:
        notifications = await service.get_notifications(
            skip=skip,
            limit=limit,
            channel=channel,
            status=status,
            recipient=recipient
        )
        return notifications
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve notifications: {str(e)}")

@router.get("/notifications/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: UUID = Path(..., description="Notification ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get a specific notification by ID."""
    try:
        notification = await service.get_notification(notification_id)
        if not notification:
            raise HTTPException(status_code=404, detail="Notification not found")
        return notification
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve notification: {str(e)}")

@router.post("/notifications/{notification_id}/retry", response_model=NotificationResponse)
async def retry_notification(
    background_tasks: BackgroundTasks,
    notification_id: UUID = Path(..., description="Notification ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Retry a failed notification.
    
    Attempts to resend a notification that previously failed delivery.
    """
    try:
        # Retry in background
        background_tasks.add_task(service.retry_notification, notification_id)
        return {"message": "Notification retry queued", "status": "queued"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retry notification: {str(e)}")

# =============================================================================
# NOTIFICATION CHANNEL ENDPOINTS
# =============================================================================

@router.post("/channels", response_model=NotificationChannelResponse, status_code=201)
async def create_notification_channel(
    channel_data: NotificationChannelCreate,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Create a new notification channel configuration.
    
    Channels define the delivery methods and their specific configurations.
    """
    try:
        channel = await service.create_notification_channel(channel_data)
        return channel
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create notification channel: {str(e)}")

@router.get("/channels", response_model=List[NotificationChannelResponse])
async def get_notification_channels(
    channel_type: Optional[NotificationChannel] = Query(None, description="Filter by channel type"),
    active_only: bool = Query(True, description="Return only active channels"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get notification channels with optional filtering."""
    try:
        channels = await service.get_notification_channels(
            channel_type=channel_type,
            active_only=active_only
        )
        return channels
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve notification channels: {str(e)}")

@router.put("/channels/{channel_id}", response_model=NotificationChannelResponse)
async def update_notification_channel(
    channel_data: NotificationChannelUpdate,
    channel_id: UUID = Path(..., description="Channel ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Update an existing notification channel configuration."""
    try:
        channel = await service.update_notification_channel(channel_id, channel_data)
        if not channel:
            raise HTTPException(status_code=404, detail="Notification channel not found")
        return channel
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update notification channel: {str(e)}")

@router.post("/channels/{channel_id}/test", response_model=Dict[str, Any])
async def test_notification_channel(
    channel_id: UUID = Path(..., description="Channel ID"),
    test_message: str = Query(..., description="Test message to send"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Test a notification channel configuration.
    
    Sends a test message through the specified channel to verify connectivity and configuration.
    """
    try:
        result = await service.test_notification_channel(channel_id, test_message)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test notification channel: {str(e)}")

# =============================================================================
# NOTIFICATION PREFERENCES ENDPOINTS
# =============================================================================

@router.post("/preferences", response_model=NotificationPreferenceResponse, status_code=201)
async def create_notification_preference(
    preference_data: NotificationPreferenceCreate,
    service: NotificationService = Depends(get_notification_service)
):
    """
    Create notification preferences for a user.
    
    Preferences control which notifications a user receives and through which channels.
    """
    try:
        preference = await service.create_notification_preference(preference_data)
        return preference
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create notification preference: {str(e)}")

@router.get("/preferences/{user_id}", response_model=List[NotificationPreferenceResponse])
async def get_user_notification_preferences(
    user_id: str = Path(..., description="User ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Get notification preferences for a specific user."""
    try:
        preferences = await service.get_user_notification_preferences(user_id)
        return preferences
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve notification preferences: {str(e)}")

@router.put("/preferences/{preference_id}", response_model=NotificationPreferenceResponse)
async def update_notification_preference(
    preference_data: NotificationPreferenceUpdate,
    preference_id: UUID = Path(..., description="Preference ID"),
    service: NotificationService = Depends(get_notification_service)
):
    """Update an existing notification preference."""
    try:
        preference = await service.update_notification_preference(preference_id, preference_data)
        if not preference:
            raise HTTPException(status_code=404, detail="Notification preference not found")
        return preference
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update notification preference: {str(e)}")

# =============================================================================
# DASHBOARD & REPORTING ENDPOINTS
# =============================================================================

@router.get("/dashboard", response_model=NotificationDashboard)
async def get_notification_dashboard(
    time_range: int = Query(24, ge=1, le=168, description="Time range in hours (max 1 week)"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get notification system dashboard data.
    
    Provides comprehensive statistics and metrics for the notification system.
    """
    try:
        dashboard = await service.get_notification_dashboard(time_range)
        return dashboard
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve notification dashboard: {str(e)}")

@router.get("/reports/delivery", response_model=NotificationReport)
async def get_delivery_report(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    channel: Optional[NotificationChannel] = Query(None, description="Filter by channel"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get notification delivery report.
    
    Provides detailed analytics on notification delivery performance and statistics.
    """
    try:
        report = await service.get_delivery_report(start_date, end_date, channel)
        return report
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate delivery report: {str(e)}")

@router.get("/reports/alerts", response_model=Dict[str, Any])
async def get_alert_report(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    severity: Optional[AlertSeverity] = Query(None, description="Filter by severity"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get alert system report.
    
    Provides analytics on alert generation, acknowledgment, and resolution patterns.
    """
    try:
        report = await service.get_alert_report(start_date, end_date, severity)
        return report
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate alert report: {str(e)}")

# =============================================================================
# SYSTEM HEALTH & MONITORING ENDPOINTS
# =============================================================================

@router.get("/health", response_model=NotificationHealthResponse)
async def get_notification_system_health(
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get notification system health status.
    
    Provides comprehensive health information including channel status, queue depths, and performance metrics.
    """
    try:
        health = await service.get_system_health()
        return health
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve system health: {str(e)}")

@router.get("/metrics", response_model=Dict[str, Any])
async def get_notification_metrics(
    time_range: int = Query(24, ge=1, le=168, description="Time range in hours"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get detailed notification system metrics.
    
    Provides performance metrics, delivery statistics, and system utilization data.
    """
    try:
        metrics = await service.get_system_metrics(time_range)
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve system metrics: {str(e)}")

@router.post("/maintenance/cleanup", response_model=Dict[str, Any])
async def cleanup_old_notifications(
    background_tasks: BackgroundTasks,
    days_to_keep: int = Query(30, ge=1, le=365, description="Days of data to keep"),
    service: NotificationService = Depends(get_notification_service)
):
    """
    Clean up old notification data.
    
    Removes old notifications and logs to maintain system performance.
    Runs as a background task to avoid blocking the API.
    """
    try:
        background_tasks.add_task(service.cleanup_old_data, days_to_keep)
        return {"message": f"Cleanup started for data older than {days_to_keep} days"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start cleanup: {str(e)}")

@router.get("/stats/summary", response_model=Dict[str, Any])
async def get_notification_summary_stats(
    service: NotificationService = Depends(get_notification_service)
):
    """
    Get summary statistics for the notification system.
    
    Provides high-level overview of system usage and performance.
    """
    try:
        stats = await service.get_summary_statistics()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve summary statistics: {str(e)}")
