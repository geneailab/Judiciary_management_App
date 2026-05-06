from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from decimal import Decimal
import uuid

User = get_user_model()

class FilingType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    
    # Requirements
    required_documents = models.JSONField(default=list, blank=True)  # List of required document types
    optional_documents = models.JSONField(default=list, blank=True)  # List of optional document types
    validation_rules = models.JSONField(default=dict, blank=True)  # Custom validation rules
    
    # Fees
    base_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    additional_fees = models.JSONField(default=dict, blank=True)  # Additional fee structure
    
    # Processing
    auto_approve = models.BooleanField(default=False)  # Auto-approve if validation passes
    requires_payment = models.BooleanField(default=True)
    processing_time_days = models.PositiveIntegerField(default=5)  # Expected processing time
    
    # Permissions
    allowed_user_types = models.JSONField(default=list, blank=True)  # User types allowed to file
    court_types = models.JSONField(default=list, blank=True)  # Applicable court types
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.code} - {self.name}"

class EFiling(models.Model):
    FILING_STATUS = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('under_review', 'Under Review'),
        ('payment_pending', 'Payment Pending'),
        ('payment_failed', 'Payment Failed'),
        ('validated', 'Validated'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('filed', 'Filed'),
        ('cancelled', 'Cancelled'),
    ]
    
    PRIORITY_LEVELS = [
        ('normal', 'Normal'),
        ('urgent', 'Urgent'),
        ('emergency', 'Emergency'),
    ]
    
    # Unique identifiers
    filing_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    filing_number = models.CharField(max_length=50, unique=True, blank=True)
    
    # Basic information
    filing_type = models.ForeignKey(FilingType, on_delete=models.CASCADE, related_name='filings')
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='efilings', null=True, blank=True)
    court = models.ForeignKey('courts.Court', on_delete=models.CASCADE, related_name='efilings')
    
    # Filing details
    title = models.CharField(max_length=255)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_LEVELS, default='normal')
    
    # Parties information
    filer_name = models.CharField(max_length=200)
    filer_email = models.EmailField()
    filer_phone = models.CharField(max_length=15, blank=True)
    filer_address = models.TextField()
    
    # Legal representation
    is_self_represented = models.BooleanField(default=False)
    lawyer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='efiling_representations',
        limit_choices_to={'user_type': 'lawyer'}
    )
    bar_number = models.CharField(max_length=50, blank=True)  # Lawyer's bar number
    
    # Status and tracking
    status = models.CharField(max_length=20, choices=FILING_STATUS, default='draft')
    submission_date = models.DateTimeField(null=True, blank=True)
    expected_completion_date = models.DateField(null=True, blank=True)
    actual_completion_date = models.DateField(null=True, blank=True)
    
    # Financial
    total_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fee_paid = models.BooleanField(default=False)
    payment_reference = models.CharField(max_length=100, blank=True)
    payment_date = models.DateTimeField(null=True, blank=True)
    
    # Processing
    assigned_clerk = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_efilings',
        limit_choices_to={'user_type': 'clerk'}
    )
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_efilings'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    # Validation and rejection
    validation_errors = models.JSONField(default=list, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)  # Additional filing-specific data
    
    # Tracking
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_efilings')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['filing_type', 'status']),
            models.Index(fields=['court', 'submission_date']),
            models.Index(fields=['created_by', 'status']),
            models.Index(fields=['case', 'status']),
        ]
    
    def __str__(self):
        return f"{self.filing_number or self.filing_id} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.filing_number and self.status == 'submitted':
            self.filing_number = self.generate_filing_number()
        
        if self.status == 'submitted' and not self.submission_date:
            self.submission_date = timezone.now()
        
        super().save(*args, **kwargs)
    
    def generate_filing_number(self):
        """Generate unique filing number"""
        year = timezone.now().year
        court_code = self.court.court_type.upper()[:3]
        filing_type_code = self.filing_type.code
        
        # Get the last filing number for this year and court
        last_filing = EFiling.objects.filter(
            filing_number__startswith=f"EF/{filing_type_code}/{court_code}/{year}"
        ).order_by('-filing_number').first()
        
        if last_filing:
            last_number = int(last_filing.filing_number.split('/')[-1])
            new_number = last_number + 1
        else:
            new_number = 1
        
        return f"EF/{filing_type_code}/{court_code}/{year}/{new_number:06d}"
    
    def calculate_total_fee(self):
        """Calculate total filing fee"""
        base_fee = self.filing_type.base_fee
        additional_fees = Decimal('0')
        
        # Calculate additional fees based on filing type rules
        if self.filing_type.additional_fees:
            for fee_type, amount in self.filing_type.additional_fees.items():
                if fee_type in self.metadata:
                    additional_fees += Decimal(str(amount))
        
        self.total_fee = base_fee + additional_fees
        return self.total_fee

class EFilingDocument(models.Model):
    DOCUMENT_STATUS = [
        ('uploaded', 'Uploaded'),
        ('validated', 'Validated'),
        ('rejected', 'Rejected'),
        ('accepted', 'Accepted'),
    ]
    
    efiling = models.ForeignKey(EFiling, on_delete=models.CASCADE, related_name='documents')
    document = models.ForeignKey('documents.Document', on_delete=models.CASCADE)
    document_type = models.CharField(max_length=100)  # Type as per filing requirements
    is_required = models.BooleanField(default=True)
    
    # Validation
    status = models.CharField(max_length=20, choices=DOCUMENT_STATUS, default='uploaded')
    validation_errors = models.JSONField(default=list, blank=True)
    validated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    
    # Order and organization
    order = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', 'created_at']
        unique_together = ['efiling', 'document']
    
    def __str__(self):
        return f"{self.document.title} for {self.efiling}"

class EFilingWorkflow(models.Model):
    WORKFLOW_STATUS = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('skipped', 'Skipped'),
        ('failed', 'Failed'),
    ]
    
    efiling = models.ForeignKey(EFiling, on_delete=models.CASCADE, related_name='workflow_steps')
    step_name = models.CharField(max_length=100)
    step_order = models.PositiveIntegerField()
    
    # Step details
    description = models.TextField(blank=True)
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=WORKFLOW_STATUS, default='pending')
    
    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    
    # Results
    result_data = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['step_order']
        unique_together = ['efiling', 'step_name']
    
    def __str__(self):
        return f"{self.efiling} - {self.step_name}"

class EFilingPayment(models.Model):
    PAYMENT_STATUS = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
        ('cancelled', 'Cancelled'),
    ]
    
    PAYMENT_METHODS = [
        ('card', 'Credit/Debit Card'),
        ('bank_transfer', 'Bank Transfer'),
        ('mobile_money', 'Mobile Money'),
        ('cash', 'Cash'),
        ('waiver', 'Fee Waiver'),
    ]
    
    efiling = models.OneToOneField(EFiling, on_delete=models.CASCADE, related_name='payment')
    payment_reference = models.CharField(max_length=100, unique=True)
    
    # Payment details
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')
    
    # Transaction details
    transaction_id = models.CharField(max_length=100, blank=True)
    gateway_response = models.JSONField(default=dict, blank=True)
    
    # Timing
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Receipt
    receipt_number = models.CharField(max_length=50, blank=True)
    receipt_generated = models.BooleanField(default=False)
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"Payment {self.payment_reference} for {self.efiling}"
    
    def save(self, *args, **kwargs):
        if not self.payment_reference:
            self.payment_reference = self.generate_payment_reference()
        super().save(*args, **kwargs)
    
    def generate_payment_reference(self):
        """Generate unique payment reference"""
        import random
        import string
        return f"PAY{''.join(random.choices(string.ascii_uppercase + string.digits, k=10))}"

class EFilingNotification(models.Model):
    NOTIFICATION_TYPES = [
        ('submission_received', 'Submission Received'),
        ('payment_required', 'Payment Required'),
        ('payment_confirmed', 'Payment Confirmed'),
        ('under_review', 'Under Review'),
        ('validation_failed', 'Validation Failed'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('filed', 'Filed'),
        ('reminder', 'Reminder'),
    ]
    
    DELIVERY_METHODS = [
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('in_app', 'In-App'),
        ('push', 'Push Notification'),
    ]
    
    NOTIFICATION_STATUS = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
        ('bounced', 'Bounced'),
    ]
    
    efiling = models.ForeignKey(EFiling, on_delete=models.CASCADE, related_name='notifications')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='efiling_notifications')
    
    # Notification details
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES)
    delivery_method = models.CharField(max_length=20, choices=DELIVERY_METHODS)
    status = models.CharField(max_length=20, choices=NOTIFICATION_STATUS, default='pending')
    
    # Content
    subject = models.CharField(max_length=255)
    message = models.TextField()
    template_data = models.JSONField(default=dict, blank=True)
    
    # Delivery tracking
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    # Error handling
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    max_retries = models.PositiveIntegerField(default=3)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_notification_type_display()} for {self.efiling}"

class EFilingAudit(models.Model):
    ACTION_TYPES = [
        ('created', 'Created'),
        ('submitted', 'Submitted'),
        ('validated', 'Validated'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('payment_made', 'Payment Made'),
        ('document_added', 'Document Added'),
        ('document_removed', 'Document Removed'),
        ('status_changed', 'Status Changed'),
        ('assigned', 'Assigned'),
        ('commented', 'Commented'),
    ]
    
    efiling = models.ForeignKey(EFiling, on_delete=models.CASCADE, related_name='audit_logs')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=20, choices=ACTION_TYPES)
    
    # Details
    description = models.TextField()
    old_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    
    # Context
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.user.username} - {self.get_action_display()} - {self.efiling}"
