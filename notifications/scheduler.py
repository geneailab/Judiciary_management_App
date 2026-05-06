import logging
from typing import Dict, List, Any, Optional, Tuple
from django.utils import timezone
from django.db.models import Q, Count
from django.contrib.auth import get_user_model
from datetime import timedelta, datetime, time
import pytz
from .models import (
    Notification, NotificationQueue, NotificationPreference,
    NotificationTemplate, NotificationChannel
)

User = get_user_model()
logger = logging.getLogger(__name__)

class SmartNotificationScheduler:
    """Smart notification scheduling system with intelligent timing and optimization"""
    
    def __init__(self):
        self.rate_limits = {
            'email': {'per_hour': 100, 'per_day': 1000},
            'sms': {'per_hour': 50, 'per_day': 500},
            'push': {'per_hour': 200, 'per_day': 2000},
            'in_app': {'per_hour': 500, 'per_day': 5000},
            'webhook': {'per_hour': 300, 'per_day': 3000}
        }
    
    def calculate_optimal_send_time(
        self,
        recipient: User,
        notification_type: str,
        priority: str = 'normal',
        content_object: Any = None
    ) -> datetime:
        """Calculate the optimal time to send a notification"""
        
        try:
            # Get user preferences
            preferences = getattr(recipient, 'notification_preferences', None)
            if not preferences:
                preferences = NotificationPreference.objects.get_or_create(user=recipient)[0]
            
            # Check quiet hours
            if self._is_in_quiet_hours(preferences):
                return self._calculate_next_available_time(preferences)
            
            # Get user's timezone
            user_tz = pytz.timezone(preferences.timezone or 'UTC')
            now = timezone.now().astimezone(user_tz)
            
            # Priority-based scheduling
            if priority == 'urgent':
                return timezone.now()
            elif priority == 'high':
                return self._calculate_high_priority_time(now, preferences)
            else:
                return self._calculate_optimal_engagement_time(now, preferences)
                
        except Exception as e:
            logger.error(f"Error calculating optimal send time: {str(e)}")
            return timezone.now()
    
    def _is_in_quiet_hours(self, preferences: NotificationPreference) -> bool:
        """Check if current time is within user's quiet hours"""
        if not preferences.quiet_hours_start or not preferences.quiet_hours_end:
            return False
        
        now = timezone.now()
        user_tz = pytz.timezone(preferences.timezone or 'UTC')
        local_time = now.astimezone(user_tz).time()
        
        start_time = preferences.quiet_hours_start
        end_time = preferences.quiet_hours_end
        
        # Handle quiet hours that span midnight
        if start_time > end_time:
            return local_time >= start_time or local_time <= end_time
        else:
            return start_time <= local_time <= end_time
    
    def _calculate_next_available_time(self, preferences: NotificationPreference) -> datetime:
        """Calculate the next available time outside quiet hours"""
        now = timezone.now()
        user_tz = pytz.timezone(preferences.timezone or 'UTC')
        local_now = now.astimezone(user_tz)
        
        if not preferences.quiet_hours_end:
            return now
        
        # If we're in quiet hours, schedule for when they end
        if self._is_in_quiet_hours(preferences):
            end_time = preferences.quiet_hours_end
            next_available = local_now.replace(
                hour=end_time.hour,
                minute=end_time.minute,
                second=0,
                microsecond=0
            )
            
            # If the calculated time is in the past, move to next day
            if next_available <= local_now:
                next_available += timedelta(days=1)
            
            return next_available.astimezone(pytz.UTC)
        
        return now
    
    def _calculate_high_priority_time(
        self,
        now: datetime,
        preferences: NotificationPreference
    ) -> datetime:
        """Calculate send time for high priority notifications"""
        # For high priority, send within next 2 hours during active hours
        for hour_offset in range(1, 3):
            target_time = now + timedelta(hours=hour_offset)
            
            # Check if this time is outside quiet hours
            if not self._is_in_quiet_hours(preferences):
                return target_time.astimezone(pytz.UTC)
        
        # If all times are in quiet hours, send at next available time
        return self._calculate_next_available_time(preferences)
    
    def _calculate_optimal_engagement_time(
        self,
        now: datetime,
        preferences: NotificationPreference
    ) -> datetime:
        """Calculate optimal time for maximum user engagement"""
        # Default: send during business hours (9 AM - 5 PM)
        business_start = time(9, 0)
        business_end = time(17, 0)
        
        if business_start <= now.time() <= business_end:
            return now.astimezone(pytz.UTC)
        else:
            # Schedule for next business day
            next_business = now.replace(hour=9, minute=0, second=0, microsecond=0)
            if next_business <= now:
                next_business += timedelta(days=1)
            return next_business.astimezone(pytz.UTC)
    
    def check_rate_limits(self, channel: str, recipient: User = None) -> Tuple[bool, Dict[str, Any]]:
        """Check if sending would exceed rate limits"""
        now = timezone.now()
        hour_ago = now - timedelta(hours=1)
        day_ago = now - timedelta(days=1)
        
        # Get rate limits for channel
        limits = self.rate_limits.get(channel, {'per_hour': 100, 'per_day': 1000})
        
        # Count recent notifications
        recent_hour = Notification.objects.filter(
            channel=channel,
            created_at__gte=hour_ago
        ).count()
        
        recent_day = Notification.objects.filter(
            channel=channel,
            created_at__gte=day_ago
        ).count()
        
        # Check if limits would be exceeded
        hourly_ok = recent_hour < limits['per_hour']
        daily_ok = recent_day < limits['per_day']
        
        return (hourly_ok and daily_ok, {
            'hourly_used': recent_hour,
            'hourly_limit': limits['per_hour'],
            'daily_used': recent_day,
            'daily_limit': limits['per_day'],
            'can_send': hourly_ok and daily_ok
        })
    
    def schedule_notification(
        self,
        template: NotificationTemplate,
        recipient: User,
        context: Dict[str, Any] = None,
        priority: str = 'normal',
        content_object: Any = None,
        immediate: bool = False
    ) -> Notification:
        """Schedule a notification with optimal timing"""
        
        from .services import NotificationService
        
        notification_service = NotificationService()
        
        # Create the notification
        notification = notification_service.create_notification(
            template=template,
            recipient=recipient,
            context=context,
            priority=priority,
            content_object=content_object
        )
        
        if immediate:
            scheduled_time = timezone.now()
        else:
            scheduled_time = self.calculate_optimal_send_time(
                recipient, template.notification_type, priority, content_object
            )
        
        # Create or update queue entry
        queue_item, created = NotificationQueue.objects.get_or_create(
            notification=notification,
            defaults={
                'priority': self._priority_score(priority),
                'scheduled_for': scheduled_time
            }
        )
        
        if not created:
            queue_item.scheduled_for = scheduled_time
            queue_item.priority = self._priority_score(priority)
            queue_item.save()
        
        logger.info(f"Scheduled notification {notification.id} for {scheduled_time}")
        return notification
    
    def _priority_score(self, priority: str) -> int:
        """Convert priority to numeric score for sorting"""
        priority_scores = {
            'urgent': 4,
            'high': 3,
            'normal': 2,
            'low': 1
        }
        return priority_scores.get(priority, 2)
