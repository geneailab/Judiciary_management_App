from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, UserProfile, AuditLog

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'user_type', 'is_active_judge', 'date_joined')
    list_filter = ('user_type', 'is_active_judge', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {
            'fields': ('user_type', 'phone_number', 'bar_number', 'employee_id', 'is_active_judge')
        }),
    )

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'specialization', 'years_of_experience')
    search_fields = ('user__username', 'specialization')

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'model_name', 'timestamp')
    list_filter = ('action', 'model_name', 'timestamp')
    search_fields = ('user__username', 'description')
    readonly_fields = ('timestamp',)
