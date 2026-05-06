from django.contrib import admin
from .models import (
    NotificationTemplate, NotificationPreference, Notification,
    NotificationBatch, NotificationChannel, NotificationLog, UnsubscribeToken
)

@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'notification_type', 'channel', 'is_active', 'created_at')
    list_filter = ('notification_type', 'channel', 'is_active', 'created_at')
    search_fields = ('name', 'notification_type')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('subject', 'recipient', 'channel', 'status', 'priority', 'created_at')
    list_filter = ('channel', 'status', 'priority', 'created_at')
    search_fields = ('subject', 'recipient__email', 'recipient__first_name', 'recipient__last_name')
    readonly_fields = ('created_at', 'updated_at', 'sent_at', 'delivered_at', 'read_at')

@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_case_updates', 'sms_enabled', 'push_enabled', 'created_at')
    list_filter = ('email_case_updates', 'sms_enabled', 'push_enabled', 'created_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')

@admin.register(NotificationBatch)
class NotificationBatchAdmin(admin.ModelAdmin):
    list_display = ('name', 'template', 'status', 'total_recipients', 'sent_count', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('name', 'template__name')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(NotificationChannel)
class NotificationChannelAdmin(admin.ModelAdmin):
    list_display = ('name', 'channel_type', 'provider', 'is_active', 'created_at')
    list_filter = ('channel_type', 'provider', 'is_active', 'created_at')
    search_fields = ('name', 'provider')

@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ('notification', 'event_type', 'timestamp')
    list_filter = ('event_type', 'timestamp')
    search_fields = ('notification__subject',)
    readonly_fields = ('timestamp',)

@admin.register(UnsubscribeToken)
class UnsubscribeTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'channel', 'created_at', 'used_at')
    list_filter = ('notification_type', 'channel', 'created_at', 'used_at')
    search_fields = ('user__email', 'token')
