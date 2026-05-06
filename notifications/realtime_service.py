import json
import logging
from typing import Dict, List, Optional, Any
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import (
    RealTimeNotification, RealTimeNotificationChannel, ChannelSubscription,
    WebSocketConnection, NotificationBroadcast
)

User = get_user_model()
logger = logging.getLogger(__name__)

class RealTimeNotificationService:
    """Service for handling real-time notifications via WebSocket"""
    
    def __init__(self):
        self.channel_layer = get_channel_layer()
    
    def send_notification(
        self,
        recipient: User,
        notification_type: str,
        title: str,
        message: str,
        data: Dict[str, Any] = None,
        priority: str = 'normal',
        requires_acknowledgment: bool = False,
        auto_dismiss_seconds: Optional[int] = None,
        content_object: Any = None,
        group_id: str = None,
        is_group_primary: bool = False
    ) -> RealTimeNotification:
        """Send a real-time notification to a specific user"""
        
        try:
            # Create the notification
            notification = RealTimeNotification.objects.create(
                recipient=recipient,
                notification_type=notification_type,
                title=title,
                message=message,
                data=data or {},
                priority=priority,
                requires_acknowledgment=requires_acknowledgment,
                auto_dismiss_seconds=auto_dismiss_seconds,
                content_object=content_object,
                group_id=group_id or '',
                is_group_primary=is_group_primary
            )
            
            # Send via WebSocket
            self._send_to_websocket(notification)
            
            logger.info(f"Real-time notification sent to {recipient.username}: {title}")
            return notification
            
        except Exception as e:
            logger.error(f"Failed to send real-time notification: {str(e)}")
            raise
    
    def broadcast_notification(
        self,
        notification_type: str,
        title: str,
        message: str,
        data: Dict[str, Any] = None,
        priority: str = 'normal',
        target_roles: List[str] = None,
        target_channels: List[str] = None,
        exclude_users: List[User] = None,
        requires_acknowledgment: bool = False,
        auto_dismiss_seconds: Optional[int] = None
    ) -> Dict[str, int]:
        """Broadcast a notification to multiple users"""
        
        try:
            # Get target users
            users = self._get_broadcast_recipients(
                target_roles=target_roles,
                target_channels=target_channels,
                exclude_users=exclude_users or []
            )
            
            sent_count = 0
            failed_count = 0
            
            for user in users:
                try:
                    self.send_notification(
                        recipient=user,
                        notification_type=notification_type,
                        title=title,
                        message=message,
                        data=data,
                        priority=priority,
                        requires_acknowledgment=requires_acknowledgment,
                        auto_dismiss_seconds=auto_dismiss_seconds
                    )
                    sent_count += 1
                except Exception as e:
                    logger.error(f"Failed to send broadcast notification to {user.username}: {str(e)}")
                    failed_count += 1
            
            logger.info(f"Broadcast notification sent to {sent_count} users, {failed_count} failed")
            return {
                'sent_count': sent_count,
                'failed_count': failed_count
            }
            
        except Exception as e:
            logger.error(f"Failed to broadcast notification: {str(e)}")
            raise
    
    def send_to_channel(
        self,
        channel_name: str,
        notification_type: str,
        title: str,
        message: str,
        data: Dict[str, Any] = None,
        priority: str = 'normal',
        requires_acknowledgment: bool = False,
        auto_dismiss_seconds: Optional[int] = None
    ) -> Dict[str, int]:
        """Send notification to all subscribers of a channel"""
        
        try:
            channel = RealTimeNotificationChannel.objects.get(
                name=channel_name,
                is_active=True
            )
            
            # Get channel subscribers
            subscribers = User.objects.filter(
                channel_subscriptions__channel=channel,
                channel_subscriptions__is_active=True
            ).distinct()
            
            sent_count = 0
            failed_count = 0
            
            for subscriber in subscribers:
                try:
                    self.send_notification(
                        recipient=subscriber,
                        notification_type=notification_type,
                        title=title,
                        message=message,
                        data=data,
                        priority=priority,
                        requires_acknowledgment=requires_acknowledgment,
                        auto_dismiss_seconds=auto_dismiss_seconds
                    )
                    sent_count += 1
                except Exception as e:
                    logger.error(f"Failed to send channel notification to {subscriber.username}: {str(e)}")
                    failed_count += 1
            
            logger.info(f"Channel notification sent to {sent_count} subscribers, {failed_count} failed")
            return {
                'sent_count': sent_count,
                'failed_count': failed_count,
                'channel': channel_name
            }
            
        except RealTimeNotificationChannel.DoesNotExist:
            logger.error(f"Channel not found: {channel_name}")
            raise
        except Exception as e:
            logger.error(f"Failed to send channel notification: {str(e)}")
            raise
    
    def mark_as_read(self, notification_id: int, user: User) -> bool:
        """Mark a notification as read"""
        try:
            notification = RealTimeNotification.objects.get(
                id=notification_id,
                recipient=user
            )
            notification.read_at = timezone.now()
            notification.save()
            return True
        except RealTimeNotification.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Failed to mark notification as read: {str(e)}")
            return False
    
    def acknowledge_notification(self, notification_id: int, user: User) -> bool:
        """Acknowledge a notification"""
        try:
            notification = RealTimeNotification.objects.get(
                id=notification_id,
                recipient=user
            )
            notification.acknowledged_at = timezone.now()
            notification.save()
            return True
        except RealTimeNotification.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Failed to acknowledge notification: {str(e)}")
            return False
    
    def dismiss_notification(self, notification_id: int, user: User) -> bool:
        """Dismiss a notification"""
        try:
            notification = RealTimeNotification.objects.get(
                id=notification_id,
                recipient=user
            )
            notification.dismissed_at = timezone.now()
            notification.save()
            return True
        except RealTimeNotification.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Failed to dismiss notification: {str(e)}")
            return False
    
    def get_user_notifications(
        self,
        user: User,
        limit: int = 50,
        unread_only: bool = False,
        notification_type: str = None
    ) -> List[RealTimeNotification]:
        """Get notifications for a user"""
        try:
            queryset = RealTimeNotification.objects.filter(recipient=user)
            
            if unread_only:
                queryset = queryset.filter(read_at__isnull=True)
            
            if notification_type:
                queryset = queryset.filter(notification_type=notification_type)
            
            return list(queryset.order_by('-sent_at')[:limit])
            
        except Exception as e:
            logger.error(f"Failed to get user notifications: {str(e)}")
            return []
    
    # Private helper methods
    
    def _send_to_websocket(self, notification: RealTimeNotification):
        """Send notification via WebSocket"""
        try:
            notification_data = {
                'id': notification.id,
                'type': notification.notification_type,
                'title': notification.title,
                'message': notification.message,
                'data': notification.data,
                'priority': notification.priority,
                'sent_at': notification.sent_at.isoformat(),
                'requires_acknowledgment': notification.requires_acknowledgment,
                'auto_dismiss_seconds': notification.auto_dismiss_seconds,
                'group_id': notification.group_id,
                'is_group_primary': notification.is_group_primary,
            }
            
            # Send to user's WebSocket group (only if channel layer is available)
            if self.channel_layer:
                try:
                    async_to_sync(self.channel_layer.group_send)(
                        f"user_{notification.recipient.id}",
                        {
                            'type': 'notification_message',
                            'notification': notification_data
                        }
                    )
                except Exception as e:
                    logger.warning(f"WebSocket send failed: {str(e)}")
            
            # Mark as delivered
            notification.delivered_at = timezone.now()
            notification.save()
            
        except Exception as e:
            logger.error(f"Failed to send via WebSocket: {str(e)}")
    
    def _get_broadcast_recipients(
        self,
        target_roles: List[str] = None,
        target_channels: List[str] = None,
        exclude_users: List[User] = None
    ) -> List[User]:
        """Get list of users for broadcast"""
        users = User.objects.filter(is_active=True)
        
        if target_roles:
            users = users.filter(role__in=target_roles)
        
        if target_channels:
            channel_users = User.objects.filter(
                channel_subscriptions__channel__name__in=target_channels,
                channel_subscriptions__is_active=True
            ).distinct()
            users = users.intersection(channel_users)
        
        if exclude_users:
            users = users.exclude(id__in=[user.id for user in exclude_users])
        
        return list(users)
