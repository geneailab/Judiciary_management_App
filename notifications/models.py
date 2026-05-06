from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone
from django.core.validators import EmailValidator
import json

User = get_user_model()

class NotificationTemplate(models.Model):
    """Templates for different types of notifications"""
    NOTIFICATION_TYPES = [
        ('case_created', 'Case Created'),
        ('case_updated', 'Case Updated'),
        ('case_assigned', 'Case Assigned'),
        ('hearing_scheduled', 'Hearing Scheduled'),
        ('hearing_reminder', 'Hearing Reminder'),
        ('hearing_cancelled', 'Hearing Cancelled'),
        ('document_filed', 'Document Filed'),
        ('document_approved', 'Document Approved'),
        ('document_rejected', 'Document Rejected'),
        ('efiling_submitted', 'E-Filing Submitted'),
        ('efiling_approved', 'E-Filing Approved'),
        ('efiling_rejected', 'E-Filing Rejected'),
        ('payment_required', 'Payment Required'),
        ('payment_received', 'Payment Received'),
        ('task_assigned', 'Task Assigned'),
        ('task_reminder', 'Task Reminder'),
        ('workflow_completed', 'Workflow Completed'),
        ('judge_assigned', 'Judge Assigned'),
        ('court_announcement', 'Court Announcement'),
        ('system_maintenance', 'System Maintenance'),
        ('password_reset', 'Password Reset'),
        ('account_locked', 'Account Locked'),
    ]
    
    CHANNELS = [
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('push', 'Push Notification'),
        ('in_app', 'In-App Notification'),
        ('webhook', 'Webhook'),
    ]
    
    name = models.CharField(max_length=200)
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    channel = models.CharField(max_length=20, choices=CHANNELS)
    subject_template = models.CharField(max_length=500, blank=True)
    body_template = models.TextField()
    html_template = models.TextField(blank=True)
    variables = models.JSONField(default=list)  # Available template variables
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_templates'
        unique_together = ['notification_type', 'channel']
        ordering = ['name']

class NotificationPreference(models.Model):
    """User notification preferences"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='notification_preferences')
    
    # Email preferences
    email_case_updates = models.BooleanField(default=True)
    email_hearing_reminders = models.BooleanField(default=True)
    email_document_notifications = models.BooleanField(default=True)
    email_system_announcements = models.BooleanField(default=True)
    email_marketing = models.BooleanField(default=False)
    
    # SMS preferences
    sms_enabled = models.BooleanField(default=False)
    sms_hearing_reminders = models.BooleanField(default=False)
    sms_urgent_updates = models.BooleanField(default=False)
    phone_number = models.CharField(max_length=20, blank=True)
    
    # Push notification preferences
    push_enabled = models.BooleanField(default=True)
    push_case_updates = models.BooleanField(default=True)
    push_hearing_reminders = models.BooleanField(default=True)
    push_document_notifications = models.BooleanField(default=True)
    
    # In-app preferences
    in_app_enabled = models.BooleanField(default=True)
    in_app_sound = models.BooleanField(default=True)
    
    # Timing preferences
    hearing_reminder_hours = models.IntegerField(default=24)  # Hours before hearing
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    timezone = models.CharField(max_length=50, default='UTC')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_preferences'

class Notification(models.Model):
    """Individual notification instances"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    template = models.ForeignKey(NotificationTemplate, on_delete=models.CASCADE)
    
    # Content
    subject = models.CharField(max_length=500)
    message = models.TextField()
    html_content = models.TextField(blank=True)
    
    # Metadata
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal')
    channel = models.CharField(max_length=20, choices=NotificationTemplate.CHANNELS)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Related object (generic foreign key)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Delivery tracking
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    clicked_at = models.DateTimeField(null=True, blank=True)
    
    # Scheduling
    scheduled_for = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # External tracking
    external_id = models.CharField(max_length=200, blank=True)  # Provider message ID
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)
    max_retries = models.IntegerField(default=3)
    
    # Metadata
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'status', 'created_at']),
            models.Index(fields=['channel', 'status', 'scheduled_for']),
            models.Index(fields=['template', 'created_at']),
        ]

class NotificationBatch(models.Model):
    """Batch notifications for bulk sending"""
    name = models.CharField(max_length=200)
    template = models.ForeignKey(NotificationTemplate, on_delete=models.CASCADE)
    recipients = models.JSONField(default=list)  # List of user IDs
    filters = models.JSONField(default=dict)  # Recipient filters
    
    # Content overrides
    subject_override = models.CharField(max_length=500, blank=True)
    message_override = models.TextField(blank=True)
    
    # Scheduling
    scheduled_for = models.DateTimeField(null=True, blank=True)
    
    # Status tracking
    total_recipients = models.IntegerField(default=0)
    sent_count = models.IntegerField(default=0)
    delivered_count = models.IntegerField(default=0)
    failed_count = models.IntegerField(default=0)
    
    status = models.CharField(max_length=20, choices=[
        ('draft', 'Draft'),
        ('scheduled', 'Scheduled'),
        ('sending', 'Sending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ], default='draft')
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_batches'
        ordering = ['-created_at']

class NotificationChannel(models.Model):
    """Configuration for notification channels"""
    name = models.CharField(max_length=100)
    channel_type = models.CharField(max_length=20, choices=NotificationTemplate.CHANNELS)
    is_active = models.BooleanField(default=True)
    
    # Configuration settings
    settings = models.JSONField(default=dict)
    
    # Rate limiting
    rate_limit_per_minute = models.IntegerField(default=60)
    rate_limit_per_hour = models.IntegerField(default=1000)
    rate_limit_per_day = models.IntegerField(default=10000)
    
    # Provider settings
    provider = models.CharField(max_length=100, blank=True)  # e.g., 'sendgrid', 'twilio'
    api_key = models.CharField(max_length=500, blank=True)
    api_secret = models.CharField(max_length=500, blank=True)
    webhook_url = models.URLField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_channels'
        ordering = ['name']

class NotificationLog(models.Model):
    """Detailed logging for notification delivery"""
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='logs')
    event_type = models.CharField(max_length=50)  # 'sent', 'delivered', 'bounced', 'clicked', etc.
    timestamp = models.DateTimeField(auto_now_add=True)
    details = models.JSONField(default=dict)
    
    class Meta:
        db_table = 'notification_logs'
        ordering = ['-timestamp']

class UnsubscribeToken(models.Model):
    """Tokens for unsubscribe functionality"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.CharField(max_length=100, unique=True)
    notification_type = models.CharField(max_length=50, blank=True)  # Specific type or all
    channel = models.CharField(max_length=20, blank=True)  # Specific channel or all
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'unsubscribe_tokens'
        ordering = ['-created_at']

class NotificationQueue(models.Model):
    """Queue for processing notifications"""
    notification = models.OneToOneField(Notification, on_delete=models.CASCADE)
    priority = models.IntegerField(default=0)  # Higher number = higher priority
    scheduled_for = models.DateTimeField()
    attempts = models.IntegerField(default=0)
    last_attempt = models.DateTimeField(null=True, blank=True)
    next_attempt = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'notification_queue'
        ordering = ['-priority', 'scheduled_for']
        indexes = [
            models.Index(fields=['scheduled_for', 'attempts']),
            models.Index(fields=['priority', 'scheduled_for']),
        ]

class RealTimeNotification(models.Model):
    """Real-time notifications for WebSocket delivery"""
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
        ('critical', 'Critical'),
    ]
    
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='realtime_notifications')
    notification_type = models.CharField(max_length=50)
    title = models.CharField(max_length=200)
    message = models.TextField()
    data = models.JSONField(default=dict)  # Additional data for the notification
    
    # Real-time specific fields
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal')
    requires_acknowledgment = models.BooleanField(default=False)
    auto_dismiss_seconds = models.IntegerField(null=True, blank=True)  # Auto-dismiss after X seconds
    
    # Delivery tracking
    sent_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    dismissed_at = models.DateTimeField(null=True, blank=True)
    
    # Related object
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Group notifications
    group_id = models.CharField(max_length=100, blank=True)  # For grouping related notifications
    is_group_primary = models.BooleanField(default=False)  # Primary notification in a group
    
    class Meta:
        db_table = 'realtime_notifications'
        ordering = ['-sent_at']
        indexes = [
            models.Index(fields=['recipient', 'sent_at']),
            models.Index(fields=['notification_type', 'sent_at']),
            models.Index(fields=['group_id', 'sent_at']),
        ]

class WebSocketConnection(models.Model):
    """Track active WebSocket connections"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='websocket_connections')
    connection_id = models.CharField(max_length=100, unique=True)
    session_key = models.CharField(max_length=100)
    user_agent = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    # Connection status
    is_active = models.BooleanField(default=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    disconnected_at = models.DateTimeField(null=True, blank=True)
    last_heartbeat = models.DateTimeField(auto_now_add=True)
    
    # Subscription info
    subscribed_channels = models.JSONField(default=list)  # List of channel names
    notification_preferences = models.JSONField(default=dict)
    
    class Meta:
        db_table = 'websocket_connections'
        ordering = ['-connected_at']
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['connection_id']),
        ]

class RealTimeNotificationChannel(models.Model):
    """Real-time notification channels for grouping and targeting"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)  # Can anyone subscribe?
    is_active = models.BooleanField(default=True)
    
    # Channel settings
    max_subscribers = models.IntegerField(null=True, blank=True)  # Null = unlimited
    retention_days = models.IntegerField(default=30)  # How long to keep notifications
    
    # Access control
    allowed_roles = models.JSONField(default=list)  # List of user roles that can subscribe
    allowed_users = models.ManyToManyField(User, blank=True, related_name='allowed_realtime_channels')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'realtime_notification_channels'
        ordering = ['name']

class ChannelSubscription(models.Model):
    """User subscriptions to notification channels"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='channel_subscriptions')
    channel = models.ForeignKey(RealTimeNotificationChannel, on_delete=models.CASCADE, related_name='subscriptions')
    
    # Subscription settings
    is_active = models.BooleanField(default=True)
    notification_types = models.JSONField(default=list)  # Specific notification types to receive
    priority_filter = models.CharField(max_length=20, blank=True)  # Minimum priority to receive
    
    # Delivery preferences
    real_time_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=False)
    sms_enabled = models.BooleanField(default=False)
    
    subscribed_at = models.DateTimeField(auto_now_add=True)
    unsubscribed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'channel_subscriptions'
        unique_together = ['user', 'channel']
        ordering = ['-subscribed_at']

class NotificationBroadcast(models.Model):
    """System-wide broadcast notifications"""
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=50, default='system_announcement')
    
    # Targeting
    target_roles = models.JSONField(default=list)  # List of user roles to target
    target_channels = models.ManyToManyField(RealTimeNotificationChannel, blank=True)
    exclude_users = models.ManyToManyField(User, blank=True, related_name='excluded_broadcasts')
    
    # Scheduling
    scheduled_for = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # Delivery settings
    priority = models.CharField(max_length=20, choices=RealTimeNotification.PRIORITY_CHOICES, default='normal')
    requires_acknowledgment = models.BooleanField(default=False)
    auto_dismiss_seconds = models.IntegerField(null=True, blank=True)
    
    # Status
    is_active = models.BooleanField(default=True)
    sent_count = models.IntegerField(default=0)
    acknowledged_count = models.IntegerField(default=0)
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_broadcasts')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_broadcasts'
        ordering = ['-created_at']

class NotificationAnalytics(models.Model):
    """Analytics for notification performance"""
    date = models.DateField()
    notification_type = models.CharField(max_length=50)
    channel = models.CharField(max_length=20)
    
    # Counts
    sent_count = models.IntegerField(default=0)
    delivered_count = models.IntegerField(default=0)
    read_count = models.IntegerField(default=0)
    clicked_count = models.IntegerField(default=0)
    failed_count = models.IntegerField(default=0)
    
    # Timing
    avg_delivery_time = models.FloatField(null=True, blank=True)  # in seconds
    avg_read_time = models.FloatField(null=True, blank=True)  # in seconds
    
    # Engagement
    open_rate = models.FloatField(null=True, blank=True)  # percentage
    click_rate = models.FloatField(null=True, blank=True)  # percentage
    
    class Meta:
        db_table = 'notification_analytics'
        unique_together = ['date', 'notification_type', 'channel']
        ordering = ['-date']
