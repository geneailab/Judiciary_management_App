from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Q
from django.utils import timezone
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.core.cache import cache

from .models import (
    NotificationTemplate, NotificationPreference, Notification,
    NotificationBatch, NotificationChannel, UnsubscribeToken
)
from .serializers import (
    NotificationTemplateSerializer, NotificationPreferenceSerializer,
    NotificationSerializer, NotificationBatchSerializer, NotificationChannelSerializer,
    NotificationStatsSerializer, BulkNotificationSerializer, NotificationPreferencesUpdateSerializer
)
from .services import NotificationService
from accounts.permissions import IsAdminOrManager

User = get_user_model()

class NotificationTemplateViewSet(viewsets.ModelViewSet):
    queryset = NotificationTemplate.objects.all()
    serializer_class = NotificationTemplateSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    @action(detail=True, methods=['post'])
    def test_send(self, request, pk=None):
        """Test send a notification template"""
        template = self.get_object()
        recipient_id = request.data.get('recipient_id')
        test_data = request.data.get('test_data', {})
        
        if not recipient_id:
            return Response({'error': 'recipient_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            recipient = User.objects.get(id=recipient_id)
            notification_service = NotificationService()
            
            notification = notification_service.create_notification(
                template=template,
                recipient=recipient,
                context=test_data,
                priority='normal'
            )
            
            # Send immediately for testing
            success = notification_service.send_notification(notification)
            
            return Response({
                'notification_id': notification.id,
                'sent': success,
                'status': notification.status
            })
        
        except User.DoesNotExist:
            return Response({'error': 'Recipient not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter notifications for current user"""
        user = self.request.user
        queryset = Notification.objects.filter(recipient=user)
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by channel
        channel_filter = self.request.query_params.get('channel')
        if channel_filter:
            queryset = queryset.filter(channel=channel_filter)
        
        # Filter by read status
        unread_only = self.request.query_params.get('unread_only')
        if unread_only == 'true':
            queryset = queryset.filter(read_at__isnull=True)
        
        return queryset.select_related('template', 'recipient')
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark notification as read"""
        notification = self.get_object()
        
        if notification.recipient != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        if not notification.read_at:
            notification.read_at = timezone.now()
            notification.save(update_fields=['read_at'])
        
        return Response({'status': 'marked_as_read'})
    
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """Mark all notifications as read for current user"""
        updated_count = Notification.objects.filter(
            recipient=request.user,
            read_at__isnull=True
        ).update(read_at=timezone.now())
        
        return Response({'marked_read': updated_count})
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get notification statistics for current user"""
        user = request.user
        cache_key = f"notification_stats_{user.id}"
        cached_stats = cache.get(cache_key)
        
        if cached_stats:
            return Response(cached_stats)
        
        now = timezone.now()
        today = now.date()
        week_ago = now - timedelta(days=7)
        
        # Calculate statistics
        total_notifications = Notification.objects.filter(recipient=user).count()
        unread_notifications = Notification.objects.filter(
            recipient=user, read_at__isnull=True
        ).count()
        notifications_today = Notification.objects.filter(
            recipient=user, created_at__date=today
        ).count()
        notifications_this_week = Notification.objects.filter(
            recipient=user, created_at__gte=week_ago
        ).count()
        
        # Calculate delivery rate
        sent_notifications = Notification.objects.filter(
            recipient=user, status__in=['sent', 'delivered']
        ).count()
        delivery_rate = (sent_notifications / max(total_notifications, 1)) * 100
        
        # Channel statistics
        channel_stats = Notification.objects.filter(recipient=user).values('channel').annotate(
            count=Count('id')
        ).order_by('-count')
        
        # Recent notifications
        recent_notifications = Notification.objects.filter(
            recipient=user
        ).order_by('-created_at')[:5]
        
        stats_data = {
            'total_notifications': total_notifications,
            'unread_notifications': unread_notifications,
            'notifications_today': notifications_today,
            'notifications_this_week': notifications_this_week,
            'delivery_rate': round(delivery_rate, 2),
            'channel_stats': {item['channel']: item['count'] for item in channel_stats},
            'recent_notifications': NotificationSerializer(recent_notifications, many=True).data
        }
        
        # Cache for 5 minutes
        cache.set(cache_key, stats_data, 300)
        
        serializer = NotificationStatsSerializer(stats_data)
        return Response(serializer.data)

class NotificationPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return NotificationPreference.objects.filter(user=self.request.user)
    
    def get_object(self):
        """Get or create notification preferences for current user"""
        preferences, created = NotificationPreference.objects.get_or_create(
            user=self.request.user
        )
        return preferences
    
    @action(detail=False, methods=['get', 'put'])
    def my_preferences(self, request):
        """Get or update current user's notification preferences"""
        preferences = self.get_object()
        
        if request.method == 'GET':
            serializer = NotificationPreferenceSerializer(preferences)
            return Response(serializer.data)
        
        elif request.method == 'PUT':
            serializer = NotificationPreferencesUpdateSerializer(
                preferences, data=request.data, partial=True
            )
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class NotificationBatchViewSet(viewsets.ModelViewSet):
    queryset = NotificationBatch.objects.all()
    serializer_class = NotificationBatchSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def send(self, request, pk=None):
        """Send a notification batch"""
        batch = self.get_object()
        
        if batch.status != 'draft':
            return Response(
                {'error': 'Batch can only be sent from draft status'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            notification_service = NotificationService()
            result = notification_service.send_batch(batch)
            
            return Response({
                'batch_id': batch.id,
                'status': batch.status,
                'total_recipients': result.get('total_recipients', 0),
                'queued_notifications': result.get('queued_notifications', 0)
            })
        
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class NotificationChannelViewSet(viewsets.ModelViewSet):
    queryset = NotificationChannel.objects.all()
    serializer_class = NotificationChannelSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    @action(detail=True, methods=['post'])
    def test_connection(self, request, pk=None):
        """Test notification channel connection"""
        channel = self.get_object()
        
        try:
            notification_service = NotificationService()
            success = notification_service.test_channel(channel)
            
            return Response({
                'channel': channel.name,
                'connection_test': 'passed' if success else 'failed'
            })
        
        except Exception as e:
            return Response({
                'channel': channel.name,
                'connection_test': 'failed',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class BulkNotificationViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    def create(self, request):
        """Create bulk notifications"""
        serializer = BulkNotificationSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            notification_service = NotificationService()
            result = notification_service.create_bulk_notifications(
                template_id=serializer.validated_data['template_id'],
                recipient_ids=serializer.validated_data['recipient_ids'],
                subject_override=serializer.validated_data.get('subject_override'),
                message_override=serializer.validated_data.get('message_override'),
                scheduled_for=serializer.validated_data.get('scheduled_for'),
                priority=serializer.validated_data.get('priority', 'normal'),
                metadata=serializer.validated_data.get('metadata', {}),
                created_by=request.user
            )
            
            return Response({
                'created_notifications': result['created_count'],
                'failed_notifications': result['failed_count'],
                'batch_id': result.get('batch_id')
            })
        
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
