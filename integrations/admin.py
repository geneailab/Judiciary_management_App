from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.db.models import Count, Avg
from django.utils import timezone
from datetime import timedelta

from .models import IntegrationProvider, PaymentTransaction, IntegrationRequest


@admin.register(IntegrationProvider)
class IntegrationProviderAdmin(admin.ModelAdmin):
    """Admin configuration for IntegrationProvider"""
    
    list_display = [
        'name', 'provider_type', 'status', 'health_status', 'is_test_mode',
        'is_production_ready', 'last_health_check', 'created_at'
    ]
    list_filter = [
        'provider_type', 'status', 'health_status', 'is_test_mode',
        'is_production_ready', 'created_at'
    ]
    search_fields = ['name', 'description', 'base_url']
    readonly_fields = [
        'created_at', 'updated_at', 'last_health_check', 'health_status'
    ]
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'provider_type', 'description')
        }),
        ('API Configuration', {
            'fields': (
                'base_url', 'api_version', 'api_key', 'api_secret', 'webhook_url'
            )
        }),
        ('Authentication', {
            'fields': ('auth_type', 'auth_config')
        }),
        ('Rate Limiting', {
            'fields': (
                'rate_limit_per_minute', 'rate_limit_per_hour', 'rate_limit_per_day'
            )
        }),
        ('Status & Control', {
            'fields': (
                'status', 'is_test_mode', 'is_production_ready'
            )
        }),
        ('Monitoring', {
            'fields': (
                'health_check_url', 'last_health_check', 'health_status'
            )
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        """Add annotations for better performance"""
        return super().get_queryset(request).select_related('created_by')
    
    def save_model(self, request, obj, form, change):
        """Set created_by if creating new provider"""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
    
    actions = ['activate_providers', 'deactivate_providers', 'test_connections']
    
    def activate_providers(self, request, queryset):
        """Activate selected providers"""
        updated = queryset.update(status='active')
        self.message_user(
            request,
            f'{updated} provider(s) activated successfully.'
        )
    activate_providers.short_description = "Activate selected providers"
    
    def deactivate_providers(self, request, queryset):
        """Deactivate selected providers"""
        updated = queryset.update(status='inactive')
        self.message_user(
            request,
            f'{updated} provider(s) deactivated successfully.'
        )
    deactivate_providers.short_description = "Deactivate selected providers"
    
    def test_connections(self, request, queryset):
        """Test connections for selected providers"""
        from .services import IntegrationManager
        integration_manager = IntegrationManager()
        
        results = []
        for provider in queryset:
            try:
                # Get appropriate service
                if provider.provider_type == 'payment_gateway':
                    service = integration_manager.get_payment_service(provider.name)
                elif provider.provider_type == 'document_management':
                    service = integration_manager.get_document_service(provider.name)
                elif provider.provider_type in ['email_service', 'sms_service']:
                    service = integration_manager.get_communication_service(provider.name)
                elif provider.provider_type == 'government_api':
                    service = integration_manager.get_government_service(provider.name)
                else:
                    results.append(f"{provider.name}: Unknown provider type")
                    continue
                
                if not service:
                    results.append(f"{provider.name}: Service not available")
                    continue
                
                # Test connection
                result = service._make_request('GET', 'health')
                if result['success']:
                    provider.health_status = 'healthy'
                    results.append(f"{provider.name}: ✅ Healthy")
                else:
                    provider.health_status = 'unhealthy'
                    results.append(f"{provider.name}: ❌ Unhealthy - {result.get('error', 'Unknown error')}")
                
                provider.last_health_check = timezone.now()
                provider.save()
                
            except Exception as e:
                provider.health_status = 'error'
                provider.save()
                results.append(f"{provider.name}: ❌ Error - {str(e)}")
        
        self.message_user(
            request,
            mark_safe(f"Connection test results:<br>" + "<br>".join(results))
        )
    test_connections.short_description = "Test connections for selected providers"


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    """Admin configuration for PaymentTransaction"""
    
    list_display = [
        'transaction_id', 'payment_type', 'amount', 'currency', 'payer_name',
        'status', 'provider', 'created_at', 'processed_at'
    ]
    list_filter = [
        'payment_type', 'status', 'currency', 'provider', 'created_at',
        'processed_at'
    ]
    search_fields = [
        'transaction_id', 'external_transaction_id', 'payer_name',
        'payer_email', 'description'
    ]
    readonly_fields = [
        'transaction_id', 'external_transaction_id', 'provider_response',
        'processed_at', 'created_at', 'updated_at'
    ]
    fieldsets = (
        ('Transaction Details', {
            'fields': (
                'transaction_id', 'external_transaction_id', 'payment_type',
                'amount', 'currency', 'description'
            )
        }),
        ('Payer Information', {
            'fields': (
                'payer_name', 'payer_email', 'payer_phone', 'payer_id_number'
            )
        }),
        ('Provider Information', {
            'fields': ('provider', 'provider_response')
        }),
        ('Status & Processing', {
            'fields': ('status', 'processed_at', 'failure_reason')
        }),
        ('Related Objects', {
            'fields': ('case', 'efiling'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        """Add annotations for better performance"""
        return super().get_queryset(request).select_related(
            'provider', 'case', 'efiling', 'created_by'
        )
    
    def save_model(self, request, obj, form, change):
        """Set created_by if creating new transaction"""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
    
    actions = ['verify_payments', 'mark_as_completed', 'mark_as_failed']
    
    def verify_payments(self, request, queryset):
        """Verify selected payments"""
        from .services import IntegrationManager
        integration_manager = IntegrationManager()
        
        results = []
        for transaction in queryset:
            try:
                payment_service = integration_manager.get_payment_service(transaction.provider.name)
                if not payment_service:
                    results.append(f"{transaction.transaction_id}: Service not available")
                    continue
                
                result = payment_service.verify_payment(str(transaction.transaction_id))
                if result['success']:
                    results.append(f"{transaction.transaction_id}: ✅ Verified")
                else:
                    results.append(f"{transaction.transaction_id}: ❌ Failed - {result.get('error', 'Unknown error')}")
                    
            except Exception as e:
                results.append(f"{transaction.transaction_id}: ❌ Error - {str(e)}")
        
        self.message_user(
            request,
            mark_safe(f"Payment verification results:<br>" + "<br>".join(results))
        )
    verify_payments.short_description = "Verify selected payments"
    
    def mark_as_completed(self, request, queryset):
        """Mark selected payments as completed"""
        updated = queryset.update(
            status='completed',
            processed_at=timezone.now()
        )
        self.message_user(
            request,
            f'{updated} payment(s) marked as completed.'
        )
    mark_as_completed.short_description = "Mark selected payments as completed"
    
    def mark_as_failed(self, request, queryset):
        """Mark selected payments as failed"""
        updated = queryset.update(status='failed')
        self.message_user(
            request,
            f'{updated} payment(s) marked as failed.'
        )
    mark_as_failed.short_description = "Mark selected payments as failed"


@admin.register(IntegrationRequest)
class IntegrationRequestAdmin(admin.ModelAdmin):
    """Admin configuration for IntegrationRequest"""
    
    list_display = [
        'request_id', 'provider', 'method', 'status', 'processing_time_ms',
        'response_status_code', 'created_at'
    ]
    list_filter = [
        'provider', 'method', 'status', 'response_status_code', 'created_at'
    ]
    search_fields = [
        'request_id', 'url', 'error_message', 'provider__name'
    ]
    readonly_fields = [
        'request_id', 'request_timestamp', 'response_timestamp',
        'processing_time_ms', 'created_at', 'updated_at'
    ]
    fieldsets = (
        ('Request Information', {
            'fields': (
                'request_id', 'provider', 'method', 'url', 'headers',
                'request_data', 'request_timestamp'
            )
        }),
        ('Response Information', {
            'fields': (
                'response_status_code', 'response_data', 'response_headers',
                'response_timestamp'
            )
        }),
        ('Processing Details', {
            'fields': (
                'status', 'processing_time_ms', 'error_message', 'retry_count'
            )
        }),
        ('Context', {
            'fields': ('user', 'related_object_type', 'related_object_id'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        """Add annotations for better performance"""
        return super().get_queryset(request).select_related('provider', 'user')
    
    def has_add_permission(self, request):
        """Integration requests are created automatically"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Integration requests should not be manually edited"""
        return False
    
    def get_readonly_fields(self, request, obj=None):
        """Make all fields readonly"""
        return [field.name for field in obj._meta.fields]
    
    def changelist_view(self, request, extra_context=None):
        """Add statistics to the changelist view"""
        extra_context = extra_context or {}
        
        # Get statistics for the last 7 days
        end_date = timezone.now()
        start_date = end_date - timedelta(days=7)
        
        from django.db import models
        stats = IntegrationRequest.objects.filter(
            created_at__gte=start_date
        ).aggregate(
            total_requests=Count('id'),
            successful_requests=Count('id', filter=models.Q(status='completed')),
            failed_requests=Count('id', filter=models.Q(status='failed')),
            avg_response_time=Avg('processing_time_ms')
        )
        
        extra_context['stats'] = stats
        extra_context['stats_period'] = 'Last 7 days'
        
        return super().changelist_view(request, extra_context)
