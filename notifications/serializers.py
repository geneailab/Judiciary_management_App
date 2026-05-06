from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    NotificationTemplate, NotificationPreference, Notification,
    NotificationBatch, NotificationChannel, UnsubscribeToken
)

User = get_user_model()

class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')

class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = '__all__'
        read_only_fields = ('user', 'created_at', 'updated_at')

class NotificationSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source='recipient.get_full_name', read_only=True)
    template_name = serializers.CharField(source='template.name', read_only=True)
    is_read = serializers.SerializerMethodField()
    
    class Meta:
        model = Notification
        fields = '__all__'
        read_only_fields = (
            'sent_at', 'delivered_at', 'read_at', 'clicked_at',
            'external_id', 'error_message', 'retry_count',
            'created_at', 'updated_at'
        )
    
    def get_is_read(self, obj):
        return obj.read_at is not None

class NotificationBatchSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source='template.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = NotificationBatch
        fields = '__all__'
        read_only_fields = (
            'total_recipients', 'sent_count', 'delivered_count', 'failed_count',
            'status', 'created_by', 'created_at', 'updated_at'
        )

class NotificationChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationChannel
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')
        extra_kwargs = {
            'api_key': {'write_only': True},
            'api_secret': {'write_only': True},
        }

class NotificationStatsSerializer(serializers.Serializer):
    """Notification statistics"""
    total_notifications = serializers.IntegerField()
    unread_notifications = serializers.IntegerField()
    notifications_today = serializers.IntegerField()
    notifications_this_week = serializers.IntegerField()
    delivery_rate = serializers.FloatField()
    channel_stats = serializers.DictField()
    recent_notifications = NotificationSerializer(many=True)

class BulkNotificationSerializer(serializers.Serializer):
    """Bulk notification creation"""
    template_id = serializers.IntegerField()
    recipient_ids = serializers.ListField(child=serializers.IntegerField())
    subject_override = serializers.CharField(required=False, allow_blank=True)
    message_override = serializers.CharField(required=False, allow_blank=True)
    scheduled_for = serializers.DateTimeField(required=False)
    priority = serializers.ChoiceField(
        choices=Notification.PRIORITY_CHOICES,
        default='normal'
    )
    metadata = serializers.DictField(required=False, default=dict)

class NotificationPreferencesUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating notification preferences"""
    class Meta:
        model = NotificationPreference
        exclude = ('user', 'created_at', 'updated_at')
