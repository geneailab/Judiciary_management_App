import json
import time
import uuid
from datetime import datetime, timedelta
from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.conf import settings
from django.utils import timezone
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class SecurityAuditLog(models.Model):
    """
    Comprehensive security audit log for compliance and monitoring
    """
    
    SEVERITY_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    EVENT_TYPES = [
        # Authentication events
        ('login_success', 'Login Success'),
        ('login_failed', 'Login Failed'),
        ('logout', 'Logout'),
        ('password_change', 'Password Change'),
        ('password_reset', 'Password Reset'),
        ('account_locked', 'Account Locked'),
        ('account_unlocked', 'Account Unlocked'),
        
        # Authorization events
        ('permission_granted', 'Permission Granted'),
        ('permission_denied', 'Permission Denied'),
        ('role_assigned', 'Role Assigned'),
        ('role_removed', 'Role Removed'),
        
        # Data access events
        ('data_viewed', 'Data Viewed'),
        ('data_created', 'Data Created'),
        ('data_modified', 'Data Modified'),
        ('data_deleted', 'Data Deleted'),
        ('data_exported', 'Data Exported'),
        ('data_imported', 'Data Imported'),
        
        # Security events
        ('encryption_applied', 'Encryption Applied'),
        ('decryption_requested', 'Decryption Requested'),
        ('security_alert', 'Security Alert'),
        ('suspicious_activity', 'Suspicious Activity'),
        ('brute_force_attempt', 'Brute Force Attempt'),
        
        # System events
        ('system_startup', 'System Startup'),
        ('system_shutdown', 'System Shutdown'),
        ('backup_created', 'Backup Created'),
        ('backup_restored', 'Backup Restored'),
        ('configuration_changed', 'Configuration Changed'),
        
        # API events
        ('api_access', 'API Access'),
        ('api_rate_limited', 'API Rate Limited'),
        ('api_error', 'API Error'),
        ('api_authentication_failed', 'API Authentication Failed'),
    ]
    
    # Basic information
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES, db_index=True)
    severity = models.CharField(max_length=20, choices=SEVERITY_LEVELS, default='medium')
    
    # User information
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='security_audit_logs')
    session_id = models.CharField(max_length=100, blank=True)
    
    # Request information
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    request_method = models.CharField(max_length=10, blank=True)
    request_path = models.CharField(max_length=500, blank=True)
    request_data = models.JSONField(default=dict, blank=True)
    
    # Object information (generic foreign key)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Event details
    description = models.TextField()
    details = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    # Compliance information
    compliance_standard = models.CharField(max_length=50, blank=True)  # e.g., 'ISO27001', 'GDPR'
    retention_period = models.DurationField(default=timedelta(days=2555))  # 7 years default
    
    # Processing information
    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'security_audit_logs'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['timestamp', 'event_type']),
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['ip_address', 'timestamp']),
            models.Index(fields=['severity', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.event_type} - {self.timestamp} - {self.user}"
    
    def save(self, *args, **kwargs):
        # Auto-set severity based on event type
        if not self.severity:
            self.severity = self._get_default_severity()
        
        super().save(*args, **kwargs)
        
        # Log to file system as well
        self._log_to_file()
    
    def _get_default_severity(self):
        """Get default severity based on event type"""
        high_severity_events = [
            'login_failed', 'account_locked', 'permission_denied',
            'data_deleted', 'security_alert', 'suspicious_activity',
            'brute_force_attempt', 'api_authentication_failed'
        ]
        
        critical_severity_events = [
            'system_shutdown', 'backup_restored', 'configuration_changed'
        ]
        
        if self.event_type in critical_severity_events:
            return 'critical'
        elif self.event_type in high_severity_events:
            return 'high'
        else:
            return 'medium'
    
    def _log_to_file(self):
        """Log to file system for additional backup"""
        log_entry = {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat(),
            'event_type': self.event_type,
            'severity': self.severity,
            'user_id': self.user.id if self.user else None,
            'ip_address': self.ip_address,
            'description': self.description,
            'details': self.details
        }
        
        logger.info(f"Security Audit: {json.dumps(log_entry)}")


class SecurityAlert(models.Model):
    """
    Security alerts for suspicious activities
    """
    
    ALERT_TYPES = [
        ('brute_force', 'Brute Force Attack'),
        ('suspicious_ip', 'Suspicious IP Address'),
        ('unusual_activity', 'Unusual User Activity'),
        ('data_breach', 'Potential Data Breach'),
        ('privilege_escalation', 'Privilege Escalation Attempt'),
        ('malware_detected', 'Malware Detected'),
        ('system_compromise', 'System Compromise'),
    ]
    
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('investigating', 'Investigating'),
        ('resolved', 'Resolved'),
        ('false_positive', 'False Positive'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    alert_type = models.CharField(max_length=50, choices=ALERT_TYPES)
    severity = models.CharField(max_length=20, choices=SecurityAuditLog.SEVERITY_LEVELS)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    
    # Alert details
    title = models.CharField(max_length=200)
    description = models.TextField()
    details = models.JSONField(default=dict, blank=True)
    
    # Related audit logs
    related_logs = models.ManyToManyField(SecurityAuditLog, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    # Assignment
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_alerts')
    
    class Meta:
        db_table = 'security_alerts'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.alert_type} - {self.title}"


class ComplianceReport(models.Model):
    """
    Compliance reports for regulatory requirements
    """
    
    REPORT_TYPES = [
        ('access_log', 'Access Log Report'),
        ('data_breach', 'Data Breach Report'),
        ('security_incident', 'Security Incident Report'),
        ('audit_trail', 'Audit Trail Report'),
        ('encryption_status', 'Encryption Status Report'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report_type = models.CharField(max_length=50, choices=REPORT_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField()
    
    # Report data
    report_data = models.JSONField(default=dict)
    generated_at = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateTimeField()
    
    # Compliance information
    compliance_standard = models.CharField(max_length=50)
    generated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    class Meta:
        db_table = 'compliance_reports'
        ordering = ['-generated_at']
    
    def __str__(self):
        return f"{self.report_type} - {self.title}"
