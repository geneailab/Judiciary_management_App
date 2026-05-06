from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.validators import URLValidator
import uuid
import json

User = get_user_model()


class IntegrationProvider(models.Model):
    """External service providers and their configurations"""
    
    PROVIDER_TYPES = [
        ('payment_gateway', 'Payment Gateway'),
        ('document_management', 'Document Management System'),
        ('email_service', 'Email Service'),
        ('sms_service', 'SMS Service'),
        ('government_api', 'Government API'),
        ('legal_database', 'Legal Database'),
        ('banking_api', 'Banking API'),
        ('identity_verification', 'Identity Verification'),
        ('court_system', 'Court System'),
        ('law_enforcement', 'Law Enforcement API'),
        ('custom', 'Custom Integration'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('testing', 'Testing'),
        ('maintenance', 'Under Maintenance'),
    ]
    
    name = models.CharField(max_length=200, unique=True)
    provider_type = models.CharField(max_length=50, choices=PROVIDER_TYPES)
    description = models.TextField(blank=True)
    
    # API Configuration
    base_url = models.URLField(validators=[URLValidator()])
    api_version = models.CharField(max_length=20, default='v1')
    api_key = models.CharField(max_length=500, blank=True)
    api_secret = models.CharField(max_length=500, blank=True)
    webhook_url = models.URLField(blank=True)
    
    # Authentication
    auth_type = models.CharField(max_length=50, default='api_key')
    auth_config = models.JSONField(default=dict, blank=True)
    
    # Rate Limiting
    rate_limit_per_minute = models.IntegerField(default=60)
    rate_limit_per_hour = models.IntegerField(default=1000)
    rate_limit_per_day = models.IntegerField(default=10000)
    
    # Status and Control
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='inactive')
    is_test_mode = models.BooleanField(default=True)
    is_production_ready = models.BooleanField(default=False)
    
    # Monitoring
    health_check_url = models.URLField(blank=True)
    last_health_check = models.DateTimeField(null=True, blank=True)
    health_status = models.CharField(max_length=20, default='unknown')
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'integration_providers'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.get_provider_type_display()})"


class PaymentTransaction(models.Model):
    """Payment transactions through external payment gateways"""
    
    PAYMENT_TYPES = [
        ('filing_fee', 'Filing Fee'),
        ('court_fee', 'Court Fee'),
        ('service_fee', 'Service Fee'),
        ('fine', 'Fine'),
        ('bail', 'Bail'),
        ('other', 'Other'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]
    
    transaction_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    external_transaction_id = models.CharField(max_length=200, blank=True)
    
    # Payment Details
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='ZMW')
    description = models.TextField()
    
    # Payer Information
    payer_name = models.CharField(max_length=200)
    payer_email = models.EmailField()
    payer_phone = models.CharField(max_length=20, blank=True)
    payer_id_number = models.CharField(max_length=50, blank=True)
    
    # Provider Information
    provider = models.ForeignKey(IntegrationProvider, on_delete=models.CASCADE)
    provider_response = models.JSONField(default=dict, blank=True)
    
    # Status and Processing
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    processed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True)
    
    # Related Objects
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, null=True, blank=True)
    efiling = models.ForeignKey('efiling.EFiling', on_delete=models.CASCADE, null=True, blank=True)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payment_transactions'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.transaction_id} - {self.payment_type} - {self.amount} {self.currency}"


class IntegrationRequest(models.Model):
    """Log of all integration requests made"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('timeout', 'Timeout'),
        ('cancelled', 'Cancelled'),
    ]
    
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider = models.ForeignKey(IntegrationProvider, on_delete=models.CASCADE)
    
    # Request Details
    method = models.CharField(max_length=10)
    url = models.URLField()
    headers = models.JSONField(default=dict, blank=True)
    request_data = models.JSONField(default=dict, blank=True)
    request_timestamp = models.DateTimeField(auto_now_add=True)
    
    # Response Details
    response_status_code = models.IntegerField(null=True, blank=True)
    response_data = models.JSONField(default=dict, blank=True)
    response_headers = models.JSONField(default=dict, blank=True)
    response_timestamp = models.DateTimeField(null=True, blank=True)
    
    # Processing
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    processing_time_ms = models.IntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)
    
    # Context
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    related_object_type = models.CharField(max_length=100, blank=True)
    related_object_id = models.IntegerField(null=True, blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'integration_requests'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.request_id} - {self.provider.name} - {self.status}"
