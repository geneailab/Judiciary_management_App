import os
import uuid
from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import FileExtensionValidator
from django.utils import timezone

User = get_user_model()

def document_upload_path(instance, filename):
    """Generate upload path for documents"""
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return f"documents/{instance.case.case_number}/{filename}"

class DocumentType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    required_fields = models.JSONField(default=dict, blank=True)  # Store required metadata fields
    allowed_extensions = models.JSONField(default=list, blank=True)  # e.g., ['pdf', 'doc', 'docx']
    max_file_size = models.PositiveIntegerField(default=10485760)  # 10MB in bytes
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class Document(models.Model):
    DOCUMENT_STATUS = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('under_review', 'Under Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ]
    
    CONFIDENTIALITY_LEVELS = [
        ('public', 'Public'),
        ('restricted', 'Restricted'),
        ('confidential', 'Confidential'),
        ('secret', 'Secret'),
    ]
    
    title = models.CharField(max_length=255)
    document_type = models.ForeignKey(DocumentType, on_delete=models.CASCADE, related_name='documents')
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='documents')
    file = models.FileField(
        upload_to=document_upload_path,
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'doc', 'docx', 'txt', 'jpg', 'png'])]
    )
    file_size = models.PositiveIntegerField(editable=False)
    file_hash = models.CharField(max_length=64, editable=False)  # SHA-256 hash for integrity
    
    status = models.CharField(max_length=20, choices=DOCUMENT_STATUS, default='draft')
    confidentiality_level = models.CharField(max_length=20, choices=CONFIDENTIALITY_LEVELS, default='public')
    
    # Metadata
    description = models.TextField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)  # Additional document-specific metadata
    
    # Tracking
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_documents')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_documents')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    # Digital signature fields
    is_signed = models.BooleanField(default=False)
    signature_data = models.JSONField(default=dict, blank=True)  # Store signature metadata
    signed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='signed_documents')
    signed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['case', 'document_type']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['uploaded_by', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.case.case_number}"
    
    def save(self, *args, **kwargs):
        if self.file:
            self.file_size = self.file.size
            # Calculate file hash for integrity checking
            import hashlib
            self.file.seek(0)
            self.file_hash = hashlib.sha256(self.file.read()).hexdigest()
            self.file.seek(0)
        super().save(*args, **kwargs)

class DocumentVersion(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='versions')
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to=document_upload_path)
    file_size = models.PositiveIntegerField()
    file_hash = models.CharField(max_length=64)
    
    # Change tracking
    changes_description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-version_number']
        unique_together = ['document', 'version_number']
    
    def __str__(self):
        return f"{self.document.title} v{self.version_number}"

class DocumentAccess(models.Model):
    ACCESS_TYPES = [
        ('view', 'View'),
        ('download', 'Download'),
        ('edit', 'Edit'),
        ('delete', 'Delete'),
    ]
    
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='access_logs')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    access_type = models.CharField(max_length=20, choices=ACCESS_TYPES)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    accessed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-accessed_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.access_type} - {self.document.title}"

class DocumentShare(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='shares')
    shared_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shared_documents')
    shared_with = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_documents')
    
    # Permissions
    can_view = models.BooleanField(default=True)
    can_download = models.BooleanField(default=False)
    can_edit = models.BooleanField(default=False)
    
    # Expiry
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    last_accessed = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        unique_together = ['document', 'shared_with']
    
    def __str__(self):
        return f"{self.document.title} shared with {self.shared_with.username}"
    
    def is_expired(self):
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False

class DigitalSignature(models.Model):
    SIGNATURE_TYPES = [
        ('electronic', 'Electronic Signature'),
        ('digital', 'Digital Certificate'),
        ('biometric', 'Biometric Signature'),
    ]
    
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='signatures')
    signer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='signatures')
    signature_type = models.CharField(max_length=20, choices=SIGNATURE_TYPES)
    
    # Signature data
    signature_data = models.JSONField(default=dict)  # Store signature image, certificate, etc.
    certificate_info = models.JSONField(default=dict, blank=True)  # Digital certificate details
    
    # Verification
    is_verified = models.BooleanField(default=False)
    verification_method = models.CharField(max_length=100, blank=True)
    
    # Timestamps
    signed_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    
    # Location and device info
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    device_info = models.JSONField(default=dict, blank=True)
    location = models.CharField(max_length=255, blank=True)
    
    class Meta:
        ordering = ['-signed_at']
    
    def __str__(self):
        return f"Signature by {self.signer.username} on {self.document.title}"
