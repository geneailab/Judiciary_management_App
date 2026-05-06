import logging
from typing import Dict, List, Any, Optional
from django.utils import timezone
from django.db.models import Q, Count, Avg, Sum, F, Case, When, Value
from django.db.models.functions import TruncDate, TruncHour
from datetime import timedelta, datetime
from .models import (
    Notification, NotificationLog, NotificationAnalytics,
    RealTimeNotification, NotificationChannel, NotificationQueue
)

logger = logging.getLogger(__name__)

class NotificationAnalyticsService:
    """Advanced analytics service for notification performance and insights"""
    
    def get_delivery_metrics(self, start_date: datetime = None, end_date: datetime = None) -> Dict[str, Any]:
        """Get comprehensive delivery metrics"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        # Basic counts
        total_notifications = Notification.objects.filter(
            created_at__range=(start_date, end_date)
        ).count()
        
        sent_notifications = Notification.objects.filter(
            created_at__range=(start_date, end_date),
            status='sent'
        ).count()
        
        delivered_notifications = Notification.objects.filter(
            created_at__range=(start_date, end_date),
            status='delivered'
        ).count()
        
        failed_notifications = Notification.objects.filter(
            created_at__range=(start_date, end_date),
            status='failed'
        ).count()
        
        # Calculate rates
        delivery_rate = (delivered_notifications / total_notifications * 100) if total_notifications > 0 else 0
        failure_rate = (failed_notifications / total_notifications * 100) if total_notifications > 0 else 0
        
        return {
            'total_notifications': total_notifications,
            'sent_notifications': sent_notifications,
            'delivered_notifications': delivered_notifications,
            'failed_notifications': failed_notifications,
            'delivery_rate': round(delivery_rate, 2),
            'failure_rate': round(failure_rate, 2),
            'period': {
                'start_date': start_date,
                'end_date': end_date
            }
        }
    
    def get_channel_performance(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict[str, Any]]:
        """Get performance metrics by channel"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        channel_stats = Notification.objects.filter(
            created_at__range=(start_date, end_date)
        ).values('channel').annotate(
            total=Count('id'),
            sent=Count('id', filter=Q(status='sent')),
            delivered=Count('id', filter=Q(status='delivered')),
            failed=Count('id', filter=Q(status='failed')),
            avg_retry_count=Avg('retry_count')
        ).order_by('-total')
        
        results = []
        for stat in channel_stats:
            delivery_rate = (stat['delivered'] / stat['total'] * 100) if stat['total'] > 0 else 0
            failure_rate = (stat['failed'] / stat['total'] * 100) if stat['total'] > 0 else 0
            
            results.append({
                'channel': stat['channel'],
                'total': stat['total'],
                'sent': stat['sent'],
                'delivered': stat['delivered'],
                'failed': stat['failed'],
                'delivery_rate': round(delivery_rate, 2),
                'failure_rate': round(failure_rate, 2),
                'avg_retry_count': round(stat['avg_retry_count'] or 0, 2)
            })
        
        return results
    
    def get_notification_type_analytics(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict[str, Any]]:
        """Get analytics by notification type"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        type_stats = Notification.objects.filter(
            created_at__range=(start_date, end_date)
        ).values('template__notification_type').annotate(
            total=Count('id'),
            sent=Count('id', filter=Q(status='sent')),
            delivered=Count('id', filter=Q(status='delivered')),
            failed=Count('id', filter=Q(status='failed')),
            avg_priority_score=Avg(
                Case(
                    When(priority='low', then=Value(1)),
                    When(priority='normal', then=Value(2)),
                    When(priority='high', then=Value(3)),
                    When(priority='urgent', then=Value(4)),
                    default=Value(2)
                )
            )
        ).order_by('-total')
        
        results = []
        for stat in type_stats:
            delivery_rate = (stat['delivered'] / stat['total'] * 100) if stat['total'] > 0 else 0
            failure_rate = (stat['failed'] / stat['total'] * 100) if stat['total'] > 0 else 0
            
            results.append({
                'notification_type': stat['template__notification_type'],
                'total': stat['total'],
                'sent': stat['sent'],
                'delivered': stat['delivered'],
                'failed': stat['failed'],
                'delivery_rate': round(delivery_rate, 2),
                'failure_rate': round(failure_rate, 2),
                'avg_priority_score': round(stat['avg_priority_score'] or 2, 2)
            })
        
        return results
    
    def get_time_series_data(self, days: int = 30, interval: str = 'day') -> List[Dict[str, Any]]:
        """Get time series data for notifications"""
        start_date = timezone.now() - timedelta(days=days)
        
        if interval == 'hour':
            trunc_func = TruncHour
        else:
            trunc_func = TruncDate
        
        time_series = Notification.objects.filter(
            created_at__gte=start_date
        ).annotate(
            period=trunc_func('created_at')
        ).values('period').annotate(
            total=Count('id'),
            sent=Count('id', filter=Q(status='sent')),
            delivered=Count('id', filter=Q(status='delivered')),
            failed=Count('id', filter=Q(status='failed'))
        ).order_by('period')
        
        return list(time_series)
    
    def get_user_engagement_metrics(self, user_id: int = None, start_date: datetime = None, end_date: datetime = None) -> Dict[str, Any]:
        """Get user engagement metrics"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        base_query = Notification.objects.filter(
            created_at__range=(start_date, end_date)
        )
        
        if user_id:
            base_query = base_query.filter(recipient_id=user_id)
        
        # Engagement metrics
        total_received = base_query.count()
        total_read = base_query.filter(read_at__isnull=False).count()
        total_clicked = base_query.filter(clicked_at__isnull=False).count()
        
        # Real-time notification engagement
        realtime_base = RealTimeNotification.objects.filter(
            sent_at__range=(start_date, end_date)
        )
        if user_id:
            realtime_base = realtime_base.filter(recipient_id=user_id)
        
        realtime_total = realtime_base.count()
        realtime_read = realtime_base.filter(read_at__isnull=False).count()
        realtime_acknowledged = realtime_base.filter(acknowledged_at__isnull=False).count()
        
        # Calculate rates
        read_rate = (total_read / total_received * 100) if total_received > 0 else 0
        click_rate = (total_clicked / total_received * 100) if total_received > 0 else 0
        realtime_read_rate = (realtime_read / realtime_total * 100) if realtime_total > 0 else 0
        realtime_ack_rate = (realtime_acknowledged / realtime_total * 100) if realtime_total > 0 else 0
        
        return {
            'total_received': total_received,
            'total_read': total_read,
            'total_clicked': total_clicked,
            'read_rate': round(read_rate, 2),
            'click_rate': round(click_rate, 2),
            'realtime_total': realtime_total,
            'realtime_read': realtime_read,
            'realtime_acknowledged': realtime_acknowledged,
            'realtime_read_rate': round(realtime_read_rate, 2),
            'realtime_ack_rate': round(realtime_ack_rate, 2)
        }
    
    def get_system_health_metrics(self) -> Dict[str, Any]:
        """Get system health metrics"""
        now = timezone.now()
        last_24h = now - timedelta(hours=24)
        
        # Queue health
        pending_queue = NotificationQueue.objects.filter(
            scheduled_for__lte=now
        ).count()
        
        failed_recent = Notification.objects.filter(
            status='failed',
            updated_at__gte=last_24h
        ).count()
        
        # Channel health
        active_channels = NotificationChannel.objects.filter(is_active=True).count()
        total_channels = NotificationChannel.objects.count()
        
        # Error rate
        total_recent = Notification.objects.filter(
            created_at__gte=last_24h
        ).count()
        
        error_rate = (failed_recent / total_recent * 100) if total_recent > 0 else 0
        
        return {
            'queue_health': {
                'pending_items': pending_queue,
                'status': 'healthy' if pending_queue < 100 else 'warning' if pending_queue < 500 else 'critical'
            },
            'error_rate_24h': round(error_rate, 2),
            'channel_health': {
                'active_channels': active_channels,
                'total_channels': total_channels,
                'uptime_percentage': round((active_channels / total_channels * 100) if total_channels > 0 else 0, 2)
            }
        }
    
    def generate_insights(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict[str, Any]]:
        """Generate actionable insights from analytics data"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        insights = []
        
        # Get delivery metrics
        delivery_metrics = self.get_delivery_metrics(start_date, end_date)
        
        # Insight 1: Low delivery rate
        if delivery_metrics['delivery_rate'] < 80:
            insights.append({
                'type': 'warning',
                'title': 'Low Delivery Rate',
                'message': f"Delivery rate is {delivery_metrics['delivery_rate']}%, which is below the recommended 80% threshold.",
                'recommendation': 'Review channel configurations and check for delivery failures.',
                'priority': 'high'
            })
        
        # Insight 2: High failure rate
        if delivery_metrics['failure_rate'] > 10:
            insights.append({
                'type': 'error',
                'title': 'High Failure Rate',
                'message': f"Failure rate is {delivery_metrics['failure_rate']}%, which is above the acceptable 10% threshold.",
                'recommendation': 'Investigate failed notifications and check provider configurations.',
                'priority': 'critical'
            })
        
        return insights
    
    def export_analytics_report(self, start_date: datetime = None, end_date: datetime = None) -> Dict[str, Any]:
        """Export comprehensive analytics report"""
        if not start_date:
            start_date = timezone.now() - timedelta(days=30)
        if not end_date:
            end_date = timezone.now()
        
        return {
            'report_metadata': {
                'generated_at': timezone.now(),
                'period': {
                    'start_date': start_date,
                    'end_date': end_date
                }
            },
            'delivery_metrics': self.get_delivery_metrics(start_date, end_date),
            'channel_performance': self.get_channel_performance(start_date, end_date),
            'notification_type_analytics': self.get_notification_type_analytics(start_date, end_date),
            'time_series_data': self.get_time_series_data((end_date - start_date).days),
            'system_health': self.get_system_health_metrics(),
            'insights': self.generate_insights(start_date, end_date)
        }
