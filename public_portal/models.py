from django.db import models
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core.cache import cache
import uuid

User = get_user_model()

class PublicAccessLog(models.Model):
    ACCESS_TYPES = [
        ('case_search', 'Case Search'),
        ('case_view', 'Case View'),
        ('hearing_view', 'Hearing View'),
        ('document_view', 'Document View'),
        ('judgment_view', 'Judgment View'),
        ('statistics_view', 'Statistics View'),
    ]
    
    session_id = models.CharField(max_length=100, blank=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    
    access_type = models.CharField(max_length=20, choices=ACCESS_TYPES)
    resource_type = models.CharField(max_length=50)  # 'case', 'hearing', 'document', etc.
    resource_id = models.CharField(max_length=100, blank=True)
    
    # Search/filter parameters
    search_query = models.TextField(blank=True)
    filters_applied = models.JSONField(default=dict, blank=True)
    
    # Response info
    results_count = models.PositiveIntegerField(null=True, blank=True)
    response_time_ms = models.PositiveIntegerField(null=True, blank=True)
    
    # Geographic info (if available)
    country = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=100, blank=True)
    
    accessed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-accessed_at']
        indexes = [
            models.Index(fields=['ip_address', 'accessed_at']),
            models.Index(fields=['access_type', 'accessed_at']),
            models.Index(fields=['resource_type', 'accessed_at']),
        ]
    
    def __str__(self):
        return f"{self.access_type} from {self.ip_address} at {self.accessed_at}"

class PublicNotice(models.Model):
    NOTICE_TYPES = [
        ('general', 'General Notice'),
        ('court_closure', 'Court Closure'),
        ('system_maintenance', 'System Maintenance'),
        ('new_procedure', 'New Procedure'),
        ('fee_change', 'Fee Change'),
        ('holiday', 'Holiday Notice'),
        ('emergency', 'Emergency Notice'),
    ]
    
    PRIORITY_LEVELS = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    title = models.CharField(max_length=255)
    content = models.TextField()
    notice_type = models.CharField(max_length=20, choices=NOTICE_TYPES)
    priority = models.CharField(max_length=10, choices=PRIORITY_LEVELS, default='normal')
    
    # Applicability
    courts = models.ManyToManyField('courts.Court', blank=True)
    case_types = models.JSONField(default=list, blank=True)
    
    # Visibility
    is_active = models.BooleanField(default=True)
    show_on_homepage = models.BooleanField(default=False)
    
    # Timing
    effective_date = models.DateTimeField(default=timezone.now)
    expiry_date = models.DateTimeField(null=True, blank=True)
    
    # Attachments
    attachment = models.FileField(upload_to='public_notices/', blank=True, null=True)
    
    # Tracking
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-priority', '-effective_date']
    
    def __str__(self):
        return self.title
    
    def is_current(self):
        """Check if notice is currently active"""
        now = timezone.now()
        if not self.is_active:
            return False
        if now < self.effective_date:
            return False
        if self.expiry_date and now > self.expiry_date:
            return False
        return True

class PublicFAQ(models.Model):
    CATEGORIES = [
        ('general', 'General Information'),
        ('filing', 'Filing Procedures'),
        ('fees', 'Fees and Payments'),
        ('hearings', 'Hearings and Scheduling'),
        ('documents', 'Documents and Forms'),
        ('appeals', 'Appeals Process'),
        ('enforcement', 'Judgment Enforcement'),
        ('efiling', 'Electronic Filing'),
    ]
    
    question = models.TextField()
    answer = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORIES)
    
    # Organization
    order = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    
    # Usage tracking
    view_count = models.PositiveIntegerField(default=0)
    helpful_votes = models.PositiveIntegerField(default=0)
    not_helpful_votes = models.PositiveIntegerField(default=0)
    
    # Management
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['category', 'order', 'question']
    
    def __str__(self):
        return self.question[:100]
    
    def helpfulness_ratio(self):
        """Calculate helpfulness ratio"""
        total_votes = self.helpful_votes + self.not_helpful_votes
        if total_votes == 0:
            return 0
        return (self.helpful_votes / total_votes) * 100

class PublicForm(models.Model):
    FORM_CATEGORIES = [
        ('civil', 'Civil Matters'),
        ('criminal', 'Criminal Matters'),
        ('family', 'Family Matters'),
        ('commercial', 'Commercial Matters'),
        ('administrative', 'Administrative'),
        ('appeals', 'Appeals'),
        ('general', 'General Forms'),
    ]
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=FORM_CATEGORIES)
    
    # File
    form_file = models.FileField(upload_to='public_forms/')
    file_size = models.PositiveIntegerField(editable=False)
    
    # Metadata
    form_number = models.CharField(max_length=50, blank=True)
    version = models.CharField(max_length=20, default='1.0')
    
    # Usage
    download_count = models.PositiveIntegerField(default=0)
    
    # Applicability
    courts = models.ManyToManyField('courts.Court', blank=True)
    case_types = models.JSONField(default=list, blank=True)
    
    # Management
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['category', 'title']
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if self.form_file:
            self.file_size = self.form_file.size
        super().save(*args, **kwargs)

class PublicStatistics(models.Model):
    """Cached public statistics for performance"""
    STAT_TYPES = [
        ('daily', 'Daily Statistics'),
        ('weekly', 'Weekly Statistics'),
        ('monthly', 'Monthly Statistics'),
        ('yearly', 'Yearly Statistics'),
    ]
    
    stat_type = models.CharField(max_length=10, choices=STAT_TYPES)
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Case statistics
    total_cases = models.PositiveIntegerField(default=0)
    new_cases = models.PositiveIntegerField(default=0)
    closed_cases = models.PositiveIntegerField(default=0)
    pending_cases = models.PositiveIntegerField(default=0)
    
    # Hearing statistics
    total_hearings = models.PositiveIntegerField(default=0)
    completed_hearings = models.PositiveIntegerField(default=0)
    adjourned_hearings = models.PositiveIntegerField(default=0)
    
    # E-filing statistics
    total_efilings = models.PositiveIntegerField(default=0)
    approved_efilings = models.PositiveIntegerField(default=0)
    rejected_efilings = models.PositiveIntegerField(default=0)
    
    # Court-wise breakdown
    court_statistics = models.JSONField(default=dict, blank=True)
    case_type_statistics = models.JSONField(default=dict, blank=True)
    
    # Performance metrics
    average_case_duration_days = models.FloatField(null=True, blank=True)
    average_hearing_duration_minutes = models.FloatField(null=True, blank=True)
    
    # Cache info
    generated_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        ordering = ['-period_start']
        unique_together = ['stat_type', 'period_start', 'period_end']
    
    def __str__(self):
        return f"{self.get_stat_type_display()} - {self.period_start} to {self.period_end}"
    
    def is_expired(self):
        """Check if statistics are expired"""
        return timezone.now() > self.expires_at

class PublicFeedback(models.Model):
    FEEDBACK_TYPES = [
        ('general', 'General Feedback'),
        ('bug_report', 'Bug Report'),
        ('feature_request', 'Feature Request'),
        ('complaint', 'Complaint'),
        ('suggestion', 'Suggestion'),
        ('compliment', 'Compliment'),
    ]
    
    RATINGS = [
        (1, 'Very Poor'),
        (2, 'Poor'),
        (3, 'Average'),
        (4, 'Good'),
        (5, 'Excellent'),
    ]
    
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPES)
    subject = models.CharField(max_length=255)
    message = models.TextField()
    
    # Optional contact info
    name = models.CharField(max_length=200, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    
    # Rating
    overall_rating = models.PositiveIntegerField(choices=RATINGS, null=True, blank=True)
    
    # Context
    page_url = models.URLField(blank=True)
    user_agent = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField()
    
    # Status
    is_reviewed = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    response = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_feedback_type_display()} - {self.subject}"

class RateLimitLog(models.Model):
    """Track API rate limiting"""
    ip_address = models.GenericIPAddressField()
    endpoint = models.CharField(max_length=200)
    request_count = models.PositiveIntegerField(default=1)
    window_start = models.DateTimeField()
    window_end = models.DateTimeField()
    
    # Blocking info
    is_blocked = models.BooleanField(default=False)
    blocked_until = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
        unique_together = ['ip_address', 'endpoint', 'window_start']
    
    def __str__(self):
        return f"{self.ip_address} - {self.endpoint} ({self.request_count} requests)"
