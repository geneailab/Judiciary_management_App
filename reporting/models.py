from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone
from datetime import timedelta
import json

User = get_user_model()

class ReportTemplate(models.Model):
    """Predefined report templates"""
    REPORT_TYPES = [
        ('dashboard', 'Dashboard'),
        ('case_analytics', 'Case Analytics'),
        ('judge_performance', 'Judge Performance'),
        ('court_efficiency', 'Court Efficiency'),
        ('financial', 'Financial Report'),
        ('system_usage', 'System Usage'),
        ('custom', 'Custom Report'),
    ]
    
    name = models.CharField(max_length=200)
    report_type = models.CharField(max_length=50, choices=REPORT_TYPES)
    description = models.TextField()
    query_config = models.JSONField(default=dict)
    visualization_config = models.JSONField(default=dict)
    access_roles = models.JSONField(default=list)  # Roles that can access this report
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'reporting_templates'
        ordering = ['name']

class ReportInstance(models.Model):
    """Generated report instances"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    template = models.ForeignKey(ReportTemplate, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    parameters = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    data = models.JSONField(default=dict)
    error_message = models.TextField(blank=True)
    file_path = models.CharField(max_length=500, blank=True)  # For exported files
    generated_by = models.ForeignKey(User, on_delete=models.CASCADE)
    generated_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'report_instances'
        ordering = ['-generated_at']

class DashboardWidget(models.Model):
    """Dashboard widget configurations"""
    WIDGET_TYPES = [
        ('metric', 'Metric Card'),
        ('chart', 'Chart'),
        ('table', 'Data Table'),
        ('gauge', 'Gauge'),
        ('progress', 'Progress Bar'),
        ('list', 'List'),
    ]
    
    name = models.CharField(max_length=200)
    widget_type = models.CharField(max_length=50, choices=WIDGET_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    query_config = models.JSONField(default=dict)
    display_config = models.JSONField(default=dict)
    position = models.JSONField(default=dict)  # x, y, width, height
    refresh_interval = models.IntegerField(default=300)  # seconds
    access_roles = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'dashboard_widgets'
        ordering = ['name']

class AnalyticsEvent(models.Model):
    """System analytics and usage tracking"""
    EVENT_TYPES = [
        ('login', 'User Login'),
        ('logout', 'User Logout'),
        ('case_created', 'Case Created'),
        ('case_updated', 'Case Updated'),
        ('document_uploaded', 'Document Uploaded'),
        ('hearing_scheduled', 'Hearing Scheduled'),
        ('efiling_submitted', 'E-Filing Submitted'),
        ('report_generated', 'Report Generated'),
        ('api_call', 'API Call'),
        ('error', 'System Error'),
    ]
    
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    session_id = models.CharField(max_length=100, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    # Generic relation to any model
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    metadata = models.JSONField(default=dict)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'analytics_events'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['event_type', 'timestamp']),
            models.Index(fields=['user', 'timestamp']),
        ]

class PerformanceMetric(models.Model):
    """System and user performance metrics"""
    METRIC_TYPES = [
        ('case_resolution_time', 'Case Resolution Time'),
        ('hearing_punctuality', 'Hearing Punctuality'),
        ('document_processing_time', 'Document Processing Time'),
        ('judge_caseload', 'Judge Caseload'),
        ('court_utilization', 'Court Utilization'),
        ('efiling_success_rate', 'E-Filing Success Rate'),
        ('system_response_time', 'System Response Time'),
        ('user_satisfaction', 'User Satisfaction'),
    ]
    
    metric_type = models.CharField(max_length=50, choices=METRIC_TYPES)
    entity_type = models.CharField(max_length=50)  # 'user', 'court', 'case', 'system'
    entity_id = models.CharField(max_length=100)
    value = models.DecimalField(max_digits=15, decimal_places=4)
    unit = models.CharField(max_length=50)  # 'days', 'minutes', 'percentage', 'count'
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    metadata = models.JSONField(default=dict)
    calculated_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'performance_metrics'
        ordering = ['-calculated_at']
        indexes = [
            models.Index(fields=['metric_type', 'entity_type', 'period_start']),
            models.Index(fields=['entity_type', 'entity_id', 'calculated_at']),
        ]

class ScheduledReport(models.Model):
    """Scheduled report generation"""
    FREQUENCY_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly'),
    ]
    
    template = models.ForeignKey(ReportTemplate, on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    frequency = models.CharField(max_length=20, choices=FREQUENCY_CHOICES)
    parameters = models.JSONField(default=dict)
    recipients = models.JSONField(default=list)  # Email addresses
    next_run = models.DateTimeField()
    last_run = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'scheduled_reports'
        ordering = ['next_run']

class ReportExport(models.Model):
    """Report export tracking"""
    EXPORT_FORMATS = [
        ('pdf', 'PDF'),
        ('excel', 'Excel'),
        ('csv', 'CSV'),
        ('json', 'JSON'),
    ]
    
    report_instance = models.ForeignKey(ReportInstance, on_delete=models.CASCADE)
    format = models.CharField(max_length=20, choices=EXPORT_FORMATS)
    file_path = models.CharField(max_length=500)
    file_size = models.BigIntegerField()
    exported_by = models.ForeignKey(User, on_delete=models.CASCADE)
    exported_at = models.DateTimeField(auto_now_add=True)
    download_count = models.IntegerField(default=0)
    expires_at = models.DateTimeField()
    
    class Meta:
        db_table = 'report_exports'
        ordering = ['-exported_at']
