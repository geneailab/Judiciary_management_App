from django.contrib import admin
from .models import (
    DocumentType, Document, DocumentVersion, DocumentAccess,
    DocumentShare, DigitalSignature
)

@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at']

class DocumentVersionInline(admin.TabularInline):
    model = DocumentVersion
    extra = 0
    readonly_fields = ['version_number', 'file_size', 'file_hash', 'created_at']

class DigitalSignatureInline(admin.TabularInline):
    model = DigitalSignature
    extra = 0
    readonly_fields = ['signed_at', 'verified_at', 'ip_address']

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = [
        'title', 'document_type', 'case', 'status', 'confidentiality_level',
        'uploaded_by', 'is_signed', 'created_at'
    ]
    list_filter = [
        'document_type', 'status', 'confidentiality_level', 'is_signed',
        'created_at', 'updated_at'
    ]
    search_fields = ['title', 'description', 'case__case_number', 'case__title']
    readonly_fields = [
        'file_size', 'file_hash', 'uploaded_by', 'created_at', 'updated_at',
        'signed_at', 'reviewed_at'
    ]
    inlines = [DocumentVersionInline, DigitalSignatureInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'document_type', 'case', 'file', 'description')
        }),
        ('Classification', {
            'fields': ('status', 'confidentiality_level', 'tags', 'metadata')
        }),
        ('File Information', {
            'fields': ('file_size', 'file_hash'),
            'classes': ('collapse',)
        }),
        ('Tracking', {
            'fields': (
                'uploaded_by', 'reviewed_by', 'created_at', 'updated_at', 'reviewed_at'
            ),
            'classes': ('collapse',)
        }),
        ('Digital Signature', {
            'fields': ('is_signed', 'signed_by', 'signed_at', 'signature_data'),
            'classes': ('collapse',)
        }),
    )

@admin.register(DocumentAccess)
class DocumentAccessAdmin(admin.ModelAdmin):
    list_display = ['document', 'user', 'access_type', 'ip_address', 'accessed_at']
    list_filter = ['access_type', 'accessed_at']
    search_fields = ['document__title', 'user__username']
    readonly_fields = ['accessed_at']

@admin.register(DocumentShare)
class DocumentShareAdmin(admin.ModelAdmin):
    list_display = [
        'document', 'shared_by', 'shared_with', 'can_view', 'can_download',
        'can_edit', 'is_active', 'expires_at'
    ]
    list_filter = ['can_view', 'can_download', 'can_edit', 'is_active', 'created_at']
    search_fields = ['document__title', 'shared_by__username', 'shared_with__username']
    readonly_fields = ['created_at', 'last_accessed']
