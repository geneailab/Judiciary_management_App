from django.contrib import admin
from .models import (
    PublicAccessLog, PublicNotice, PublicFAQ, PublicForm, 
    PublicStatistics, PublicFeedback, RateLimitLog
)

@admin.register(PublicAccessLog)
class PublicAccessLogAdmin(admin.ModelAdmin):
    list_display = ['access_type', 'resource_type', 'ip_address', 'accessed_at']
    list_filter = ['access_type', 'resource_type', 'accessed_at']
    search_fields = ['ip_address', 'resource_id', 'search_query']
    readonly_fields = ['accessed_at']
    ordering = ['-accessed_at']
    
    def has_add_permission(self, request):
        return False  # Logs are created automatically

@admin.register(PublicNotice)
class PublicNoticeAdmin(admin.ModelAdmin):
    list_display = ['title', 'notice_type', 'priority', 'is_active', 'effective_date', 'created_by']
    list_filter = ['notice_type', 'priority', 'is_active', 'effective_date']
    search_fields = ['title', 'content']
    # prepopulated_fields = {'slug': ('title',)}  # No slug field in model
    filter_horizontal = ['courts']
    date_hierarchy = 'effective_date'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'content', 'notice_type', 'priority')
        }),
        ('Visibility & Timing', {
            'fields': ('is_active', 'show_on_homepage', 'effective_date', 'expiry_date')
        }),
        ('Applicability', {
            'fields': ('courts', 'case_types')
        }),
        ('Attachments', {
            'fields': ('attachment',),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_by',),
            'classes': ('collapse',)
        })
    )

@admin.register(PublicFAQ)
class PublicFAQAdmin(admin.ModelAdmin):
    list_display = ['question', 'category', 'order', 'is_featured', 'is_active', 'view_count']
    list_filter = ['category', 'is_featured', 'is_active']
    search_fields = ['question', 'answer']
    list_editable = ['order', 'is_featured', 'is_active']
    ordering = ['category', 'order']
    
    fieldsets = (
        ('Content', {
            'fields': ('question', 'answer', 'category')
        }),
        ('Organization', {
            'fields': ('order', 'is_featured', 'is_active')
        }),
        ('Usage Tracking', {
            'fields': ('view_count', 'helpful_votes', 'not_helpful_votes'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_by',),
            'classes': ('collapse',)
        })
    )

@admin.register(PublicForm)
class PublicFormAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'form_number', 'version', 'download_count', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['title', 'description', 'form_number']
    list_editable = ['is_active']
    filter_horizontal = ['courts']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'category', 'form_number', 'version')
        }),
        ('File', {
            'fields': ('form_file',)
        }),
        ('Applicability', {
            'fields': ('courts', 'case_types')
        }),
        ('Usage', {
            'fields': ('download_count', 'is_active'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_by',),
            'classes': ('collapse',)
        })
    )

@admin.register(PublicStatistics)
class PublicStatisticsAdmin(admin.ModelAdmin):
    list_display = ['stat_type', 'period_start', 'period_end', 'total_cases', 'generated_at']
    list_filter = ['stat_type', 'period_start', 'period_end']
    search_fields = ['stat_type']
    readonly_fields = ['generated_at', 'expires_at']
    date_hierarchy = 'period_start'
    
    def has_add_permission(self, request):
        return False  # Statistics are generated automatically

@admin.register(PublicFeedback)
class PublicFeedbackAdmin(admin.ModelAdmin):
    list_display = ['feedback_type', 'subject', 'name', 'overall_rating', 'is_reviewed', 'created_at']
    list_filter = ['feedback_type', 'overall_rating', 'is_reviewed', 'created_at']
    search_fields = ['subject', 'message', 'name', 'email']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Feedback Content', {
            'fields': ('feedback_type', 'subject', 'message', 'overall_rating')
        }),
        ('Contact Information', {
            'fields': ('name', 'email', 'phone'),
            'classes': ('collapse',)
        }),
        ('Context', {
            'fields': ('page_url', 'user_agent', 'ip_address'),
            'classes': ('collapse',)
        }),
        ('Review', {
            'fields': ('is_reviewed', 'reviewed_by', 'reviewed_at', 'response'),
            'classes': ('collapse',)
        })
    )

@admin.register(RateLimitLog)
class RateLimitLogAdmin(admin.ModelAdmin):
    list_display = ['ip_address', 'endpoint', 'request_count', 'is_blocked', 'window_start']
    list_filter = ['is_blocked', 'window_start', 'window_end']
    search_fields = ['ip_address', 'endpoint']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'window_start'
    
    def has_add_permission(self, request):
        return False  # Rate limit logs are created automatically
