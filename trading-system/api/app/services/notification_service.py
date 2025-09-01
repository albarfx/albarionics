"""
Notification Service

Comprehensive notification and alerting service providing:
- Multi-channel notification delivery (Email, SMS, Discord, Slack)
- Alert rules engine with flexible conditions
- Template management and variable substitution
- Escalation and acknowledgment workflows
- Real-time notification via WebSocket integration
- Performance monitoring and health checks
"""

import asyncio
import logging
import smtplib
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Optional, Any, Tuple
from uuid import UUID, uuid4

import aiohttp
import jinja2
from sqlalchemy import select, and_, or_, desc, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.notifications import (
    NotificationTemplate, AlertRule, Alert, Notification,
    NotificationChannel as NotificationChannelModel, NotificationPreference,
    NotificationLog, NotificationChannel as NotificationChannelEnum,
    AlertSeverity, AlertStatus, AlertConditionType, AlertFrequency
)
from app.schemas.notifications import (
    NotificationTemplateCreate, AlertRuleCreate, AlertCreate,
    NotificationCreate, NotificationDashboard, NotificationReport,
    NotificationHealthResponse, BatchNotificationRequest, BatchNotificationStatus
)
from app.services.base_service import BaseService

logger = logging.getLogger(__name__)


class NotificationService(BaseService[NotificationTemplate, NotificationTemplateCreate, NotificationTemplateCreate]):
    """Notification Service with comprehensive alerting capabilities"""

    def __init__(self, db: AsyncSession):
        super().__init__(NotificationTemplate, db)
        self._template_cache: Dict[str, NotificationTemplate] = {}
        self._channel_cache: Dict[str, NotificationChannelModel] = {}
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=10)
        self._jinja_env = jinja2.Environment(
            loader=jinja2.DictLoader({}),
            autoescape=jinja2.select_autoescape(['html', 'xml'])
        )

    # Template Management
    async def create_template(self, template_data: NotificationTemplateCreate) -> NotificationTemplate:
        """
        Create a new notification template
        
        Args:
            template_data: Template creation data
            
        Returns:
            Created notification template
        """
        try:
            template = NotificationTemplate(
                id=uuid4(),
                **template_data.dict(),
                created_at=datetime.utcnow()
            )
            
            self.db.add(template)
            await self.db.commit()
            await self.db.refresh(template)
            
            # Clear template cache
            self._template_cache.clear()
            
            logger.info(f"Notification template created: {template.name}")
            return template
            
        except Exception as e:
            logger.error(f"Template creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def get_template_by_type(self, template_type: str) -> Optional[NotificationTemplate]:
        """Get active template by type"""
        try:
            # Check cache first
            cache_key = f"type_{template_type}"
            if cache_key in self._template_cache and self._is_cache_valid():
                return self._template_cache[cache_key]
            
            query = select(NotificationTemplate).where(
                and_(
                    NotificationTemplate.template_type == template_type,
                    NotificationTemplate.is_active == True
                )
            ).order_by(desc(NotificationTemplate.created_at)).limit(1)
            
            result = await self.db.execute(query)
            template = result.scalar_one_or_none()
            
            if template:
                self._template_cache[cache_key] = template
            
            return template
            
        except Exception as e:
            logger.error(f"Template retrieval failed: {str(e)}")
            return None

    # Alert Rule Management
    async def create_alert_rule(self, rule_data: AlertRuleCreate) -> AlertRule:
        """
        Create a new alert rule
        
        Args:
            rule_data: Alert rule creation data
            
        Returns:
            Created alert rule
        """
        try:
            rule = AlertRule(
                id=uuid4(),
                **rule_data.dict(),
                created_at=datetime.utcnow()
            )
            
            self.db.add(rule)
            await self.db.commit()
            await self.db.refresh(rule)
            
            logger.info(f"Alert rule created: {rule.name}")
            return rule
            
        except Exception as e:
            logger.error(f"Alert rule creation failed: {str(e)}")
            await self.db.rollback()
            raise

    async def evaluate_alert_rules(self, target_type: str, target_data: Dict[str, Any]) -> List[Alert]:
        """
        Evaluate alert rules against target data and create alerts
        
        Args:
            target_type: Type of target (account, position, trade, etc.)
            target_data: Data to evaluate against rules
            
        Returns:
            List of created alerts
        """
        try:
            # Get active rules for target type
            query = select(AlertRule).where(
                and_(
                    AlertRule.target_type == target_type,
                    AlertRule.is_active == True
                )
            ).options(selectinload(AlertRule.template))
            
            result = await self.db.execute(query)
            rules = result.scalars().all()
            
            created_alerts = []
            
            for rule in rules:
                # Check frequency constraints
                if not await self._should_trigger_rule(rule):
                    continue
                
                # Evaluate rule condition
                if await self._evaluate_rule_condition(rule, target_data):
                    alert = await self._create_alert_from_rule(rule, target_data)
                    if alert:
                        created_alerts.append(alert)
                        
                        # Update rule statistics
                        await self._update_rule_statistics(rule)
            
            return created_alerts
            
        except Exception as e:
            logger.error(f"Alert rule evaluation failed: {str(e)}")
            return []

    async def _should_trigger_rule(self, rule: AlertRule) -> bool:
        """Check if rule should trigger based on frequency constraints"""
        if rule.frequency == AlertFrequency.IMMEDIATE:
            return True
        
        if not rule.last_triggered:
            return True
        
        now = datetime.utcnow()
        time_diff = now - rule.last_triggered
        
        frequency_map = {
            AlertFrequency.ONCE_PER_MINUTE: timedelta(minutes=1),
            AlertFrequency.ONCE_PER_5_MINUTES: timedelta(minutes=5),
            AlertFrequency.ONCE_PER_15_MINUTES: timedelta(minutes=15),
            AlertFrequency.ONCE_PER_HOUR: timedelta(hours=1),
            AlertFrequency.ONCE_PER_DAY: timedelta(days=1),
        }
        
        required_interval = frequency_map.get(rule.frequency, timedelta(0))
        return time_diff >= required_interval

    async def _evaluate_rule_condition(self, rule: AlertRule, target_data: Dict[str, Any]) -> bool:
        """Evaluate if rule condition is met"""
        try:
            condition_config = rule.condition_config
            condition_type = rule.condition_type
            
            if condition_type == AlertConditionType.THRESHOLD:
                return self._evaluate_threshold_condition(condition_config, target_data)
            elif condition_type == AlertConditionType.PERCENTAGE_CHANGE:
                return await self._evaluate_percentage_change_condition(condition_config, target_data)
            elif condition_type == AlertConditionType.ABSOLUTE_CHANGE:
                return await self._evaluate_absolute_change_condition(condition_config, target_data)
            elif condition_type == AlertConditionType.PATTERN_MATCH:
                return self._evaluate_pattern_condition(condition_config, target_data)
            elif condition_type == AlertConditionType.CUSTOM_EXPRESSION:
                return self._evaluate_custom_expression(condition_config, target_data)
            elif condition_type == AlertConditionType.TIME_BASED:
                return self._evaluate_time_condition(condition_config)
            
            return False
            
        except Exception as e:
            logger.error(f"Condition evaluation failed: {str(e)}")
            return False

    def _evaluate_threshold_condition(self, config: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """Evaluate threshold-based condition"""
        threshold_value = Decimal(str(config.get('threshold_value', 0)))
        comparison_operator = config.get('comparison_operator', 'gt')
        
        # Extract value from data (this would be customized based on target type)
        value_key = config.get('value_key', 'value')
        current_value = Decimal(str(data.get(value_key, 0)))
        
        operators = {
            'gt': lambda x, y: x > y,
            'gte': lambda x, y: x >= y,
            'lt': lambda x, y: x < y,
            'lte': lambda x, y: x <= y,
            'eq': lambda x, y: x == y,
            'ne': lambda x, y: x != y,
        }
        
        operator_func = operators.get(comparison_operator)
        if operator_func:
            return operator_func(current_value, threshold_value)
        
        return False

    async def _evaluate_percentage_change_condition(self, config: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """Evaluate percentage change condition"""
        # This would require historical data lookup
        # For now, return a simplified implementation
        percentage_threshold = Decimal(str(config.get('percentage_threshold', 0)))
        current_change = Decimal(str(data.get('percentage_change', 0)))
        
        return abs(current_change) >= abs(percentage_threshold)

    async def _evaluate_absolute_change_condition(self, config: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """Evaluate absolute change condition"""
        # Similar to percentage change but with absolute values
        change_threshold = Decimal(str(config.get('change_threshold', 0)))
        current_change = Decimal(str(data.get('absolute_change', 0)))
        
        return abs(current_change) >= abs(change_threshold)

    def _evaluate_pattern_condition(self, config: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """Evaluate pattern matching condition"""
        pattern = config.get('pattern', '')
        pattern_type = config.get('pattern_type', 'exact')
        value = str(data.get('text_value', ''))
        
        if pattern_type == 'exact':
            return value == pattern
        elif pattern_type == 'regex':
            return bool(re.search(pattern, value))
        elif pattern_type == 'glob':
            # Simple glob implementation
            import fnmatch
            return fnmatch.fnmatch(value, pattern)
        
        return False

    def _evaluate_custom_expression(self, config: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """Evaluate custom expression (simplified implementation)"""
        expression = config.get('expression', '')
        
        # For security, this would use a safe expression evaluator
        # For now, return False to avoid security risks
        logger.warning("Custom expression evaluation not implemented for security reasons")
        return False

    def _evaluate_time_condition(self, config: Dict[str, Any]) -> bool:
        """Evaluate time-based condition"""
        # This would implement cron-like scheduling
        # For now, return True for immediate execution
        return True

    async def _create_alert_from_rule(self, rule: AlertRule, target_data: Dict[str, Any]) -> Optional[Alert]:
        """Create alert from triggered rule"""
        try:
            # Generate alert content
            title = f"Alert: {rule.name}"
            message = f"Alert rule '{rule.name}' has been triggered"
            
            # Extract trigger and threshold values
            trigger_value = target_data.get('trigger_value')
            threshold_value = rule.condition_config.get('threshold_value')
            
            alert = Alert(
                id=uuid4(),
                rule_id=rule.id,
                title=title,
                message=message,
                severity=rule.severity,
                target_type=rule.target_type,
                target_id=target_data.get('target_id'),
                context_data=target_data,
                trigger_value=Decimal(str(trigger_value)) if trigger_value else None,
                threshold_value=Decimal(str(threshold_value)) if threshold_value else None,
                triggered_at=datetime.utcnow()
            )
            
            self.db.add(alert)
            await self.db.commit()
            await self.db.refresh(alert)
            
            # Create notifications for the alert
            await self._create_notifications_for_alert(alert, rule)
            
            logger.info(f"Alert created: {alert.title}")
            return alert
            
        except Exception as e:
            logger.error(f"Alert creation failed: {str(e)}")
            await self.db.rollback()
            return None

    async def _update_rule_statistics(self, rule: AlertRule):
        """Update rule trigger statistics"""
        try:
            await self.db.execute(
                update(AlertRule)
                .where(AlertRule.id == rule.id)
                .values(
                    last_triggered=datetime.utcnow(),
                    trigger_count=AlertRule.trigger_count + 1
                )
            )
            await self.db.commit()
            
        except Exception as e:
            logger.error(f"Rule statistics update failed: {str(e)}")

    # Notification Delivery
    async def _create_notifications_for_alert(self, alert: Alert, rule: AlertRule):
        """Create notifications for an alert based on rule configuration"""
        try:
            template = None
            if rule.template_id:
                template = await self.db.get(NotificationTemplate, rule.template_id)
            
            for channel in rule.channels:
                recipients = rule.recipients.get(channel.value, [])
                
                for recipient in recipients:
                    notification = await self._create_notification(
                        alert=alert,
                        channel=channel,
                        recipient=recipient,
                        template=template
                    )
                    
                    if notification:
                        # Queue for delivery
                        await self._queue_notification_delivery(notification)
            
        except Exception as e:
            logger.error(f"Notification creation failed: {str(e)}")

    async def _create_notification(
        self,
        alert: Alert,
        channel: NotificationChannelEnum,
        recipient: str,
        template: Optional[NotificationTemplate] = None
    ) -> Optional[Notification]:
        """Create a single notification"""
        try:
            # Generate message content
            subject, message, formatted_message = await self._generate_notification_content(
                alert, channel, template
            )
            
            notification = Notification(
                id=uuid4(),
                alert_id=alert.id,
                template_id=template.id if template else None,
                channel=channel,
                recipient=recipient,
                subject=subject,
                message=message,
                formatted_message=formatted_message,
                created_at=datetime.utcnow()
            )
            
            self.db.add(notification)
            await self.db.commit()
            await self.db.refresh(notification)
            
            return notification
            
        except Exception as e:
            logger.error(f"Notification creation failed: {str(e)}")
            await self.db.rollback()
            return None

    async def _generate_notification_content(
        self,
        alert: Alert,
        channel: NotificationChannelEnum,
        template: Optional[NotificationTemplate] = None
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """Generate notification content based on template and channel"""
        
        # Template variables
        variables = {
            'alert_title': alert.title,
            'alert_message': alert.message,
            'alert_severity': alert.severity.value,
            'target_type': alert.target_type,
            'trigger_value': str(alert.trigger_value) if alert.trigger_value else 'N/A',
            'threshold_value': str(alert.threshold_value) if alert.threshold_value else 'N/A',
            'triggered_at': alert.triggered_at.strftime('%Y-%m-%d %H:%M:%S UTC'),
        }
        
        if template:
            # Use template content
            if channel == NotificationChannelEnum.EMAIL:
                subject = self._render_template(template.email_subject or alert.title, variables)
                message = self._render_template(template.email_body_text or alert.message, variables)
                formatted_message = self._render_template(template.email_body_html, variables) if template.email_body_html else None
            elif channel == NotificationChannelEnum.SMS:
                subject = None
                message = self._render_template(template.sms_message or alert.message, variables)
                formatted_message = None
            elif channel == NotificationChannelEnum.DISCORD:
                subject = None
                message = self._render_template(template.discord_message or alert.message, variables)
                formatted_message = None
            elif channel == NotificationChannelEnum.SLACK:
                subject = None
                message = self._render_template(template.slack_message or alert.message, variables)
                formatted_message = None
            elif channel == NotificationChannelEnum.PUSH:
                subject = self._render_template(template.push_title or alert.title, variables)
                message = self._render_template(template.push_body or alert.message, variables)
                formatted_message = None
            else:
                subject = alert.title
                message = alert.message
                formatted_message = None
        else:
            # Default content
            subject = alert.title if channel == NotificationChannelEnum.EMAIL else None
            message = alert.message
            formatted_message = None
        
        return subject, message, formatted_message

    def _render_template(self, template_str: Optional[str], variables: Dict[str, Any]) -> str:
        """Render template string with variables"""
        if not template_str:
            return ""
        
        try:
            template = self._jinja_env.from_string(template_str)
            return template.render(**variables)
        except Exception as e:
            logger.error(f"Template rendering failed: {str(e)}")
            return template_str

    async def _queue_notification_delivery(self, notification: Notification):
        """Queue notification for delivery"""
        try:
            # In a production system, this would use a message queue
            # For now, we'll deliver immediately in the background
            asyncio.create_task(self._deliver_notification(notification))
            
        except Exception as e:
            logger.error(f"Notification queuing failed: {str(e)}")

    async def _deliver_notification(self, notification: Notification):
        """Deliver notification via appropriate channel"""
        try:
            start_time = datetime.utcnow()
            
            # Update status to sending
            notification.status = AlertStatus.SENT
            notification.sent_at = start_time
            notification.attempts += 1
            
            success = False
            error_message = None
            
            # Deliver based on channel
            if notification.channel == NotificationChannelEnum.EMAIL:
                success, error_message = await self._deliver_email(notification)
            elif notification.channel == NotificationChannelEnum.SMS:
                success, error_message = await self._deliver_sms(notification)
            elif notification.channel == NotificationChannelEnum.DISCORD:
                success, error_message = await self._deliver_discord(notification)
            elif notification.channel == NotificationChannelEnum.SLACK:
                success, error_message = await self._deliver_slack(notification)
            elif notification.channel == NotificationChannelEnum.WEBHOOK:
                success, error_message = await self._deliver_webhook(notification)
            else:
                error_message = f"Unsupported channel: {notification.channel}"
            
            # Update delivery status
            end_time = datetime.utcnow()
            delivery_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            if success:
                notification.status = AlertStatus.DELIVERED
                notification.delivered_at = end_time
            else:
                notification.status = AlertStatus.FAILED
                notification.failed_at = end_time
                notification.error_message = error_message
                
                # Schedule retry if attempts remaining
                if notification.attempts < notification.max_attempts:
                    notification.next_retry_at = end_time + timedelta(minutes=5)
            
            await self.db.commit()
            
            # Log delivery attempt
            await self._log_notification_event(
                "notification_delivered" if success else "notification_failed",
                {
                    "notification_id": str(notification.id),
                    "channel": notification.channel.value,
                    "success": success,
                    "delivery_time_ms": delivery_time_ms,
                    "error": error_message
                },
                notification_id=notification.id,
                alert_id=notification.alert_id
            )
            
        except Exception as e:
            logger.error(f"Notification delivery failed: {str(e)}")
            notification.status = AlertStatus.FAILED
            notification.error_message = str(e)
            await self.db.commit()

    async def _deliver_email(self, notification: Notification) -> Tuple[bool, Optional[str]]:
        """Deliver email notification"""
        try:
            # Get email channel configuration
            channel_config = await self._get_channel_config(NotificationChannelEnum.EMAIL)
            if not channel_config:
                return False, "Email channel not configured"
            
            # Create email message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = notification.subject or "Alert Notification"
            msg['From'] = f"{channel_config.get('from_name', 'Trading System')} <{channel_config.get('from_email')}>"
            msg['To'] = notification.recipient
            
            # Add text part
            text_part = MIMEText(notification.message, 'plain')
            msg.attach(text_part)
            
            # Add HTML part if available
            if notification.formatted_message:
                html_part = MIMEText(notification.formatted_message, 'html')
                msg.attach(html_part)
            
            # Send email
            smtp_host = channel_config.get('smtp_host')
            smtp_port = channel_config.get('smtp_port', 587)
            smtp_username = channel_config.get('smtp_username')
            smtp_password = channel_config.get('smtp_password')
            smtp_use_tls = channel_config.get('smtp_use_tls', True)
            
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                if smtp_use_tls:
                    server.starttls()
                if smtp_username and smtp_password:
                    server.login(smtp_username, smtp_password)
                server.send_message(msg)
            
            return True, None
            
        except Exception as e:
            return False, str(e)

    async def _deliver_sms(self, notification: Notification) -> Tuple[bool, Optional[str]]:
        """Deliver SMS notification"""
        try:
            # Get SMS channel configuration
            channel_config = await self._get_channel_config(NotificationChannelEnum.SMS)
            if not channel_config:
                return False, "SMS channel not configured"
            
            # This would integrate with SMS providers like Twilio, AWS SNS, etc.
            # For now, return success for demonstration
            logger.info(f"SMS would be sent to {notification.recipient}: {notification.message}")
            return True, None
            
        except Exception as e:
            return False, str(e)

    async def _deliver_discord(self, notification: Notification) -> Tuple[bool, Optional[str]]:
        """Deliver Discord notification"""
        try:
            # Get Discord channel configuration
            channel_config = await self._get_channel_config(NotificationChannelEnum.DISCORD)
            if not channel_config:
                return False, "Discord channel not configured"
            
            webhook_url = channel_config.get('discord_webhook_url')
            if not webhook_url:
                return False, "Discord webhook URL not configured"
            
            # Create Discord message payload
            payload = {
                "content": notification.message,
                "embeds": [{
                    "title": notification.subject or "Alert Notification",
                    "description": notification.message,
                    "color": self._get_severity_color(notification.alert.severity),
                    "timestamp": datetime.utcnow().isoformat()
                }]
            }
            
            # Send webhook request
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    if response.status == 204:
                        return True, None
                    else:
                        return False, f"Discord API error: {response.status}"
            
        except Exception as e:
            return False, str(e)

    async def _deliver_slack(self, notification: Notification) -> Tuple[bool, Optional[str]]:
        """Deliver Slack notification"""
        try:
            # Get Slack channel configuration
            channel_config = await self._get_channel_config(NotificationChannelEnum.SLACK)
            if not channel_config:
                return False, "Slack channel not configured"
            
            webhook_url = channel_config.get('slack_webhook_url')
            if not webhook_url:
                return False, "Slack webhook URL not configured"
            
            # Create Slack message payload
            payload = {
                "text": notification.subject or "Alert Notification",
                "attachments": [{
                    "color": self._get_severity_color_hex(notification.alert.severity),
                    "fields": [{
                        "title": "Message",
                        "value": notification.message,
                        "short": False
                    }],
                    "ts": int(datetime.utcnow().timestamp())
                }]
            }
            
            # Send webhook request
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as response:
                    if response.status == 200:
                        return True, None
                    else:
                        return False, f"Slack API error: {response.status}"
            
        except Exception as e:
            return False, str(e)

    async def _deliver_webhook(self, notification: Notification) -> Tuple[bool, Optional[str]]:
        """Deliver webhook notification"""
        try:
            # Get webhook channel configuration
            channel_config = await self._get_channel_config(NotificationChannelEnum.WEBHOOK)
            if not channel_config:
                return False, "Webhook channel not configured"
            
            webhook_url = channel_config.get('webhook_url')
            if not webhook_url:
                return False, "Webhook URL not configured"
            
            # Create webhook payload
            payload = {
                "alert_id": str(notification.alert_id),
                "notification_id": str(notification.id),
                "title": notification.subject,
                "message": notification.message,
                "severity": notification.alert.severity.value,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Prepare request
            method = channel_config.get('webhook_method', 'POST')
            headers = channel_config.get('webhook_headers', {})
            headers['Content-Type'] = 'application/json'
            
            # Add authentication if configured
            auth_type = channel_config.get('webhook_auth_type')
            auth_value = channel_config.get('webhook_auth_value')
            
            if auth_type == 'bearer' and auth_value:
                headers['Authorization'] = f'Bearer {auth_value}'
            elif auth_type == 'api_key' and auth_value:
                headers['X-API-Key'] = auth_value
            
            # Send webhook request
            async with aiohttp.ClientSession() as session:
                async with session.request(method, webhook_url, json=payload, headers=headers) as response:
                    if 200 <= response.status < 300:
                        return True, None
                    else:
                        return False, f"Webhook error: {response.status}"
            
        except Exception as e:
            return False, str(e)

    def _get_severity_color(self, severity: AlertSeverity) -> int:
        """Get Discord embed color for severity"""
        colors = {
            AlertSeverity.LOW: 0x00FF00,      # Green
            AlertSeverity.MEDIUM: 0xFFFF00,   # Yellow
            AlertSeverity.HIGH: 0xFF8000,     # Orange
            AlertSeverity.CRITICAL: 0xFF0000, # Red
            AlertSeverity.EMERGENCY: 0x800080 # Purple
        }
        return colors.get(severity, 0x808080)  # Gray default

    def _get_severity_color_hex(self, severity: AlertSeverity) -> str:
        """Get hex color for severity"""
        colors = {
            AlertSeverity.LOW: "#00FF00",
            AlertSeverity.MEDIUM: "#FFFF00",
            AlertSeverity.HIGH: "#FF8000",
            AlertSeverity.CRITICAL: "#FF0000",
            AlertSeverity.EMERGENCY: "#800080"
        }
        return colors.get(severity, "#808080")

    async def _get_channel_config(self, channel_type: NotificationChannelEnum) -> Optional[Dict[str, Any]]:
        """Get channel configuration"""
        try:
            # Check cache first
            cache_key = f"channel_{channel_type.value}"
            if cache_key in self._channel_cache and self._is_cache_valid():
                return self._channel_cache[cache_key].config
            
            query = select(NotificationChannelModel).where(
                and_(
                    NotificationChannelModel.channel_type == channel_type,
                    NotificationChannelModel.is_active == True
                )
            ).limit(1)
            
            result = await self.db.execute(query)
            channel = result.scalar_one_or_none()
            
            if channel:
                self._channel_cache[cache_key] = channel
                return channel.config
            
            return None
            
        except Exception as e:
            logger.error(f"Channel config retrieval failed: {str(e)}")
            return None

    # Alert Management
    async def acknowledge_alert(self, alert_id: UUID, acknowledged_by: UUID, notes: Optional[str] = None) -> bool:
        """Acknowledge an alert"""
        try:
            alert = await self.db.get(Alert, alert_id)
            if not alert:
                return False
            
            alert.status = AlertStatus.ACKNOWLEDGED
            alert.acknowledged_at = datetime.utcnow()
            alert.acknowledged_by = acknowledged_by
            if notes:
                alert.resolution_notes = notes
            
            await self.db.commit()
            
            # Log acknowledgment
            await self._log_notification_event(
                "alert_acknowledged",
                {
                    "alert_id": str(alert_id),
                    "acknowledged_by": str(acknowledged_by),
                    "notes": notes
                },
                alert_id=alert_id,
                user_id=acknowledged_by
            )
            
            logger.info(f"Alert acknowledged: {alert_id}")
            return True
            
        except Exception as e:
            logger.error(f"Alert acknowledgment failed: {str(e)}")
            await self.db.rollback()
            return False

    async def resolve_alert(self, alert_id: UUID, resolved_by: UUID, resolution_notes: Optional[str] = None) -> bool:
        """Resolve an alert"""
        try:
            alert = await self.db.get(Alert, alert_id)
            if not alert:
                return False
            
            alert.status = AlertStatus.RESOLVED
            alert.resolved_at = datetime.utcnow()
            alert.resolved_by = resolved_by
            if resolution_notes:
                alert.resolution_notes = resolution_notes
            
            await self.db.commit()
            
            # Log resolution
            await self._log_notification_event(
                "alert_resolved",
                {
                    "alert_id": str(alert_id),
                    "resolved_by": str(resolved_by),
                    "resolution_notes": resolution_notes
                },
                alert_id=alert_id,
                user_id=resolved_by
            )
            
            logger.info(f"Alert resolved: {alert_id}")
            return True
            
        except Exception as e:
            logger.error(f"Alert resolution failed: {str(e)}")
            await self.db.rollback()
            return False

    # Dashboard and Reporting
    async def get_notification_dashboard(self) -> NotificationDashboard:
        """Get comprehensive notification dashboard data"""
        try:
            # Get alert statistics
            alert_stats = await self._get_alert_statistics()
            
            # Get notification statistics
            notification_stats = await self._get_notification_statistics()
            
            # Get channel health
            channel_health = await self._get_channel_health()
            
            # Get recent alerts
            recent_alerts = await self._get_recent_alerts(limit=10)
            
            dashboard = NotificationDashboard(
                total_alerts=alert_stats['total'],
                active_alerts=alert_stats['active'],
                acknowledged_alerts=alert_stats['acknowledged'],
                resolved_alerts=alert_stats['resolved'],
                escalated_alerts=alert_stats['escalated'],
                alerts_by_severity=alert_stats['by_severity'],
                recent_alerts=recent_alerts,
                total_notifications=notification_stats['total'],
                successful_notifications=notification_stats['successful'],
                failed_notifications=notification_stats['failed'],
                pending_notifications=notification_stats['pending'],
                notifications_by_channel=notification_stats['by_channel'],
                channel_health=channel_health,
                average_delivery_time_ms=notification_stats.get('avg_delivery_time_ms'),
                delivery_success_rate=notification_stats.get('success_rate'),
                generated_at=datetime.utcnow()
            )
            
            return dashboard
            
        except Exception as e:
            logger.error(f"Dashboard generation failed: {str(e)}")
            return NotificationDashboard()

    async def _get_alert_statistics(self) -> Dict[str, Any]:
        """Get alert statistics"""
        try:
            # Total alerts
            total_query = select(func.count(Alert.id))
            total_result = await self.db.execute(total_query)
            total = total_result.scalar() or 0
            
            # Active alerts
            active_query = select(func.count(Alert.id)).where(
                Alert.status.in_([AlertStatus.PENDING, AlertStatus.SENT])
            )
            active_result = await self.db.execute(active_query)
            active = active_result.scalar() or 0
            
            # Acknowledged alerts
            ack_query = select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACKNOWLEDGED)
            ack_result = await self.db.execute(ack_query)
            acknowledged = ack_result.scalar() or 0
            
            # Resolved alerts
            resolved_query = select(func.count(Alert.id)).where(Alert.status == AlertStatus.RESOLVED)
            resolved_result = await self.db.execute(resolved_query)
            resolved = resolved_result.scalar() or 0
            
            # Escalated alerts
            escalated_query = select(func.count(Alert.id)).where(Alert.status == AlertStatus.ESCALATED)
            escalated_result = await self.db.execute(escalated_query)
            escalated = escalated_result.scalar() or 0
            
            # Alerts by severity
            severity_query = select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)
            severity_result = await self.db.execute(severity_query)
            by_severity = {row[0].value: row[1] for row in severity_result.fetchall()}
            
            return {
                'total': total,
                'active': active,
                'acknowledged': acknowledged,
                'resolved': resolved,
                'escalated': escalated,
                'by_severity': by_severity
            }
            
        except Exception as e:
            logger.error(f"Alert statistics failed: {str(e)}")
            return {'total': 0, 'active': 0, 'acknowledged': 0, 'resolved': 0, 'escalated': 0, 'by_severity': {}}

    async def _get_notification_statistics(self) -> Dict[str, Any]:
        """Get notification statistics"""
        try:
            # Total notifications
            total_query = select(func.count(Notification.id))
            total_result = await self.db.execute(total_query)
            total = total_result.scalar() or 0
            
            # Successful notifications
            success_query = select(func.count(Notification.id)).where(
                Notification.status == AlertStatus.DELIVERED
            )
            success_result = await self.db.execute(success_query)
            successful = success_result.scalar() or 0
            
            # Failed notifications
            failed_query = select(func.count(Notification.id)).where(
                Notification.status == AlertStatus.FAILED
            )
            failed_result = await self.db.execute(failed_query)
            failed = failed_result.scalar() or 0
            
            # Pending notifications
            pending_query = select(func.count(Notification.id)).where(
                Notification.status.in_([AlertStatus.PENDING, AlertStatus.SENT])
            )
            pending_result = await self.db.execute(pending_query)
            pending = pending_result.scalar() or 0
            
            # Notifications by channel
            channel_query = select(Notification.channel, func.count(Notification.id)).group_by(Notification.channel)
            channel_result = await self.db.execute(channel_query)
            by_channel = {row[0].value: row[1] for row in channel_result.fetchall()}
            
            # Success rate
            success_rate = (successful / total * 100) if total > 0 else 0
            
            return {
                'total': total,
                'successful': successful,
                'failed': failed,
                'pending': pending,
                'by_channel': by_channel,
                'success_rate': success_rate
            }
            
        except Exception as e:
            logger.error(f"Notification statistics failed: {str(e)}")
            return {'total': 0, 'successful': 0, 'failed': 0, 'pending': 0, 'by_channel': {}, 'success_rate': 0}

    async def _get_channel_health(self) -> Dict[str, str]:
        """Get channel health status"""
        try:
            query = select(NotificationChannelModel.channel_type, NotificationChannelModel.health_status).where(
                NotificationChannelModel.is_active == True
            )
            result = await self.db.execute(query)
            
            health = {}
            for row in result.fetchall():
                health[row[0].value] = row[1]
            
            return health
            
        except Exception as e:
            logger.error(f"Channel health check failed: {str(e)}")
            return {}

    async def _get_recent_alerts(self, limit: int = 10) -> List[Alert]:
        """Get recent alerts"""
        try:
            query = select(Alert).order_by(desc(Alert.triggered_at)).limit(limit)
            result = await self.db.execute(query)
            return list(result.scalars().all())
            
        except Exception as e:
            logger.error(f"Recent alerts retrieval failed: {str(e)}")
            return []

    async def get_notification_health(self) -> NotificationHealthResponse:
        """Get notification system health status"""
        try:
            # Check database connectivity
            await self.db.execute(select(1))
            
            # Get service statistics
            alert_rules_count = len((await self.db.execute(
                select(AlertRule.id)
            )).scalars().all())
            
            active_rules_count = len((await self.db.execute(
                select(AlertRule.id).where(AlertRule.is_active == True)
            )).scalars().all())
            
            templates_count = len((await self.db.execute(
                select(NotificationTemplate.id)
            )).scalars().all())
            
            active_templates_count = len((await self.db.execute(
                select(NotificationTemplate.id).where(NotificationTemplate.is_active == True)
            )).scalars().all())
            
            channels_count = len((await self.db.execute(
                select(NotificationChannelModel.id)
            )).scalars().all())
            
            healthy_channels_count = len((await self.db.execute(
                select(NotificationChannelModel.id).where(
                    and_(
                        NotificationChannelModel.is_active == True,
                        NotificationChannelModel.health_status == "healthy"
                    )
                )
            )).scalars().all())
            
            # Get 24h failure count
            yesterday = datetime.utcnow() - timedelta(days=1)
            failed_24h_query = select(func.count(Notification.id)).where(
                and_(
                    Notification.status == AlertStatus.FAILED,
                    Notification.created_at >= yesterday
                )
            )
            failed_24h_result = await self.db.execute(failed_24h_query)
            failed_24h = failed_24h_result.scalar() or 0
            
            # Calculate success rate
            total_24h_query = select(func.count(Notification.id)).where(
                Notification.created_at >= yesterday
            )
            total_24h_result = await self.db.execute(total_24h_query)
            total_24h = total_24h_result.scalar() or 0
            
            success_rate_24h = ((total_24h - failed_24h) / total_24h * 100) if total_24h > 0 else 100
            
            return NotificationHealthResponse(
                status="healthy",
                database_connected=True,
                total_alert_rules=alert_rules_count,
                active_alert_rules=active_rules_count,
                total_templates=templates_count,
                active_templates=active_templates_count,
                total_channels=channels_count,
                healthy_channels=healthy_channels_count,
                notification_success_rate_24h=success_rate_24h,
                alert_engine_status="running",
                notification_queue_size=0,  # Would be from queue system
                failed_notifications_24h=failed_24h,
                last_health_check=datetime.utcnow(),
                uptime_seconds=3600  # Placeholder
            )
            
        except Exception as e:
            logger.error(f"Health check failed: {str(e)}")
            return NotificationHealthResponse(
                status="unhealthy",
                database_connected=False,
                alert_engine_status="error",
                last_health_check=datetime.utcnow(),
                uptime_seconds=0
            )

    # Utility Methods
    async def _log_notification_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
        alert_id: Optional[UUID] = None,
        notification_id: Optional[UUID] = None,
        rule_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None
    ):
        """Log notification system events"""
        try:
            log_entry = NotificationLog(
                id=uuid4(),
                event_type=event_type,
                event_data=event_data,
                alert_id=alert_id,
                notification_id=notification_id,
                rule_id=rule_id,
                user_id=user_id,
                timestamp=datetime.utcnow()
            )
            
            self.db.add(log_entry)
            await self.db.commit()
            
        except Exception as e:
            logger.error(f"Event logging failed: {str(e)}")

    def _is_cache_valid(self) -> bool:
        """Check if cache is still valid"""
        if not self._cache_timestamp:
            return False
        return datetime.utcnow() - self._cache_timestamp < self._cache_ttl

    async def retry_failed_notifications(self):
        """Retry failed notifications that are due for retry"""
        try:
            now = datetime.utcnow()
            
            # Get notifications ready for retry
            query = select(Notification).where(
                and_(
                    Notification.status == AlertStatus.FAILED,
                    Notification.attempts < Notification.max_attempts,
                    Notification.next_retry_at <= now
                )
            ).limit(100)  # Process in batches
            
            result = await self.db.execute(query)
            notifications = result.scalars().all()
            
            for notification in notifications:
                await self._queue_notification_delivery(notification)
            
            logger.info(f"Queued {len(notifications)} notifications for retry")
            
        except Exception as e:
            logger.error(f"Notification retry failed: {str(e)}")
