from django.contrib import admin
from .models import (
    ReportTemplate, ReportInstance, DashboardWidget, 
    AnalyticsEvent, PerformanceMetric, ScheduledReport, ReportExport
)

@admin.register(ReportTemplate)
class ReportTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'report_type', 'is_active', 'created_by', 'created_at')
    list_filter = ('report_type', 'is_active', 'created_at')
    search_fields = ('name', 'description')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(ReportInstance)
class ReportInstanceAdmin(admin.ModelAdmin):
    list_display = ('title', 'template', 'status', 'generated_by', 'generated_at')
    list_filter = ('status', 'generated_at', 'template__report_type')
    search_fields = ('title', 'template__name')
    readonly_fields = ('generated_at',)

@admin.register(DashboardWidget)
class DashboardWidgetAdmin(admin.ModelAdmin):
    list_display = ('name', 'widget_type', 'is_active', 'created_by', 'created_at')
    list_filter = ('widget_type', 'is_active', 'created_at')
    search_fields = ('name', 'title')

@admin.register(AnalyticsEvent)
class AnalyticsEventAdmin(admin.ModelAdmin):
    list_display = ('event_type', 'user', 'timestamp', 'ip_address')
    list_filter = ('event_type', 'timestamp')
    search_fields = ('user__username', 'event_type')
    readonly_fields = ('timestamp',)

@admin.register(PerformanceMetric)
class PerformanceMetricAdmin(admin.ModelAdmin):
    list_display = ('metric_type', 'entity_type', 'entity_id', 'value', 'unit', 'calculated_at')
    list_filter = ('metric_type', 'entity_type', 'calculated_at')
    search_fields = ('entity_id', 'metric_type')

@admin.register(ScheduledReport)
class ScheduledReportAdmin(admin.ModelAdmin):
    list_display = ('name', 'template', 'frequency', 'next_run', 'is_active')
    list_filter = ('frequency', 'is_active', 'next_run')
    search_fields = ('name', 'template__name')

@admin.register(ReportExport)
class ReportExportAdmin(admin.ModelAdmin):
    list_display = ('report_instance', 'format', 'exported_by', 'exported_at', 'download_count')
    list_filter = ('format', 'exported_at')
    search_fields = ('report_instance__title',)
