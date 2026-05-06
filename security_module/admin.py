from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import SecurityAuditLog, SecurityAlert, ComplianceReport


@admin.register(SecurityAuditLog)
class SecurityAuditLogAdmin(admin.ModelAdmin):
    """Admin interface for SecurityAuditLog"""
    list_display = [
        'id', 'timestamp', 'event_type', 'severity', 'user', 'ip_address', 
        'description_short', 'processed'
    ]
    list_filter = [
        'event_type', 'severity', 'processed', 'timestamp', 'user'
    ]
    search_fields = ['description', 'ip_address', 'user__username']
    readonly_fields = [
        'id', 'timestamp', 'event_type', 'severity', 'user', 'session_id',
        'ip_address', 'user_agent', 'request_method', 'request_path',
        'request_data', 'description', 'details', 'metadata',
        'compliance_standard', 'processed'
    ]
    ordering = ['-timestamp']
    date_hierarchy = 'timestamp'
    
    def description_short(self, obj):
        """Short description for list display"""
        return obj.description[:100] + '...' if len(obj.description) > 100 else obj.description
    description_short.short_description = 'Description'
    
    def has_add_permission(self, request):
        """Prevent manual creation of audit logs"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Prevent editing of audit logs"""
        return False


@admin.register(SecurityAlert)
class SecurityAlertAdmin(admin.ModelAdmin):
    """Admin interface for SecurityAlert"""
    list_display = [
        'id', 'alert_type', 'severity', 'status', 'title', 'assigned_to',
        'created_at', 'resolved_at'
    ]
    list_filter = [
        'alert_type', 'severity', 'status', 'created_at', 'assigned_to'
    ]
    search_fields = ['title', 'description', 'assigned_to__username']
    readonly_fields = ['id', 'created_at', 'updated_at']
    ordering = ['-created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'alert_type', 'severity', 'status', 'title', 'description')
        }),
        ('Details', {
            'fields': ('details', 'assigned_to'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'resolved_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['assign_to_user', 'mark_as_resolved', 'mark_as_investigating']
    
    def assign_to_user(self, request, queryset):
        """Action to assign alerts to a user"""
        # This would typically show a form to select a user
        updated = queryset.update(status='investigating')
        self.message_user(request, f'{updated} alerts marked as investigating.')
    assign_to_user.short_description = "Mark selected alerts as investigating"
    
    def mark_as_resolved(self, request, queryset):
        """Action to mark alerts as resolved"""
        from django.utils import timezone
        updated = queryset.update(status='resolved', resolved_at=timezone.now())
        self.message_user(request, f'{updated} alerts marked as resolved.')
    mark_as_resolved.short_description = "Mark selected alerts as resolved"
    
    def mark_as_investigating(self, request, queryset):
        """Action to mark alerts as investigating"""
        updated = queryset.update(status='investigating')
        self.message_user(request, f'{updated} alerts marked as investigating.')
    mark_as_investigating.short_description = "Mark selected alerts as investigating"


@admin.register(ComplianceReport)
class ComplianceReportAdmin(admin.ModelAdmin):
    """Admin interface for ComplianceReport"""
    list_display = [
        'id', 'report_type', 'title', 'compliance_standard', 'generated_by',
        'generated_at', 'valid_until', 'is_valid'
    ]
    list_filter = [
        'report_type', 'compliance_standard', 'generated_at', 'generated_by'
    ]
    search_fields = ['title', 'description', 'generated_by__username']
    readonly_fields = ['id', 'generated_at', 'generated_by']
    ordering = ['-generated_at']
    date_hierarchy = 'generated_at'
    
    def is_valid(self, obj):
        """Check if report is still valid"""
        from django.utils import timezone
        return obj.valid_until > timezone.now()
    is_valid.boolean = True
    is_valid.short_description = 'Valid'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'report_type', 'title', 'description')
        }),
        ('Compliance', {
            'fields': ('compliance_standard', 'report_data')
        }),
        ('Metadata', {
            'fields': ('generated_by', 'generated_at', 'valid_until'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        """Prevent manual creation of compliance reports"""
        return False


# Custom admin site configuration
admin.site.site_header = "Judiciary Management System - Security Admin"
admin.site.site_title = "JMS Security Admin"
admin.site.index_title = "Security Administration"
