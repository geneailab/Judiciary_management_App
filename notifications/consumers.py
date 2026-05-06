import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from .models import WebSocketConnection, RealTimeNotification, RealTimeNotificationChannel, ChannelSubscription

logger = logging.getLogger(__name__)

class NotificationConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time notifications
    """
    
    async def connect(self):
        """Handle WebSocket connection"""
        self.user = self.scope.get('user', AnonymousUser())
        self.connection_id = None
        
        if isinstance(self.user, AnonymousUser):
            await self.close(code=4001)  # Unauthorized
            return
        
        # Accept the connection
        await self.accept()
        
        # Generate unique connection ID
        self.connection_id = f"{self.user.id}_{timezone.now().timestamp()}"
        
        # Store connection in database
        await self.store_connection()
        
        # Send connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'connection_id': self.connection_id,
            'user_id': self.user.id,
            'timestamp': timezone.now().isoformat()
        }))
        
        logger.info(f"WebSocket connected: {self.user.username} ({self.connection_id})")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        if self.connection_id:
            await self.remove_connection()
            logger.info(f"WebSocket disconnected: {self.user.username} ({self.connection_id})")
    
    async def receive(self, text_data):
        """Handle incoming WebSocket messages"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'subscribe':
                await self.handle_subscribe(data)
            elif message_type == 'unsubscribe':
                await self.handle_unsubscribe(data)
            elif message_type == 'acknowledge':
                await self.handle_acknowledge(data)
            elif message_type == 'dismiss':
                await self.handle_dismiss(data)
            elif message_type == 'heartbeat':
                await self.handle_heartbeat()
            elif message_type == 'get_notifications':
                await self.handle_get_notifications(data)
            else:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': f'Unknown message type: {message_type}'
                }))
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Internal server error'
            }))
    
    async def handle_subscribe(self, data):
        """Handle channel subscription"""
        channel_name = data.get('channel')
        if not channel_name:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Channel name is required'
            }))
            return
        
        success = await self.subscribe_to_channel(channel_name)
        if success:
            await self.send(text_data=json.dumps({
                'type': 'subscribed',
                'channel': channel_name,
                'timestamp': timezone.now().isoformat()
            }))
        else:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'Failed to subscribe to channel: {channel_name}'
            }))
    
    async def handle_unsubscribe(self, data):
        """Handle channel unsubscription"""
        channel_name = data.get('channel')
        if not channel_name:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Channel name is required'
            }))
            return
        
        success = await self.unsubscribe_from_channel(channel_name)
        if success:
            await self.send(text_data=json.dumps({
                'type': 'unsubscribed',
                'channel': channel_name,
                'timestamp': timezone.now().isoformat()
            }))
    
    async def handle_acknowledge(self, data):
        """Handle notification acknowledgment"""
        notification_id = data.get('notification_id')
        if not notification_id:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Notification ID is required'
            }))
            return
        
        success = await self.acknowledge_notification(notification_id)
        if success:
            await self.send(text_data=json.dumps({
                'type': 'acknowledged',
                'notification_id': notification_id,
                'timestamp': timezone.now().isoformat()
            }))
    
    async def handle_dismiss(self, data):
        """Handle notification dismissal"""
        notification_id = data.get('notification_id')
        if not notification_id:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Notification ID is required'
            }))
            return
        
        success = await self.dismiss_notification(notification_id)
        if success:
            await self.send(text_data=json.dumps({
                'type': 'dismissed',
                'notification_id': notification_id,
                'timestamp': timezone.now().isoformat()
            }))
    
    async def handle_heartbeat(self):
        """Handle heartbeat to keep connection alive"""
        await self.update_heartbeat()
        await self.send(text_data=json.dumps({
            'type': 'heartbeat',
            'timestamp': timezone.now().isoformat()
        }))
    
    async def handle_get_notifications(self, data):
        """Handle request for recent notifications"""
        limit = data.get('limit', 10)
        unread_only = data.get('unread_only', False)
        
        notifications = await self.get_recent_notifications(limit, unread_only)
        await self.send(text_data=json.dumps({
            'type': 'notifications_list',
            'notifications': notifications,
            'timestamp': timezone.now().isoformat()
        }))
    
    async def notification_message(self, event):
        """Send notification to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'notification': event['notification'],
            'timestamp': timezone.now().isoformat()
        }))
    
    # Database operations
    @database_sync_to_async
    def store_connection(self):
        """Store WebSocket connection in database"""
        try:
            WebSocketConnection.objects.create(
                user=self.user,
                connection_id=self.connection_id,
                session_key=self.scope.get('session', {}).get('session_key', ''),
                user_agent=self.scope.get('headers', {}).get(b'user-agent', b'').decode(),
                ip_address=self.scope.get('client', [''])[0],
                subscribed_channels=[],
                notification_preferences={}
            )
            return True
        except Exception as e:
            logger.error(f"Error storing connection: {str(e)}")
            return False
    
    @database_sync_to_async
    def remove_connection(self):
        """Remove WebSocket connection from database"""
        try:
            WebSocketConnection.objects.filter(
                connection_id=self.connection_id
            ).update(
                is_active=False,
                disconnected_at=timezone.now()
            )
            return True
        except Exception as e:
            logger.error(f"Error removing connection: {str(e)}")
            return False
    
    @database_sync_to_async
    def subscribe_to_channel(self, channel_name):
        """Subscribe user to a notification channel"""
        try:
            channel = RealTimeNotificationChannel.objects.get(
                name=channel_name,
                is_active=True
            )
            
            # Check if user can subscribe
            if not channel.is_public and self.user not in channel.allowed_users.all():
                return False
            
            # Create or update subscription
            subscription, created = ChannelSubscription.objects.get_or_create(
                user=self.user,
                channel=channel,
                defaults={'is_active': True}
            )
            
            if not created:
                subscription.is_active = True
                subscription.save()
            
            # Update connection subscribed channels
            connection = WebSocketConnection.objects.filter(
                connection_id=self.connection_id
            ).first()
            
            if connection:
                subscribed_channels = connection.subscribed_channels
                if channel_name not in subscribed_channels:
                    subscribed_channels.append(channel_name)
                    connection.subscribed_channels = subscribed_channels
                    connection.save()
            
            return True
        except RealTimeNotificationChannel.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Error subscribing to channel: {str(e)}")
            return False
    
    @database_sync_to_async
    def unsubscribe_from_channel(self, channel_name):
        """Unsubscribe user from a notification channel"""
        try:
            subscription = ChannelSubscription.objects.filter(
                user=self.user,
                channel__name=channel_name
            ).first()
            
            if subscription:
                subscription.is_active = False
                subscription.unsubscribed_at = timezone.now()
                subscription.save()
            
            # Update connection subscribed channels
            connection = WebSocketConnection.objects.filter(
                connection_id=self.connection_id
            ).first()
            
            if connection:
                subscribed_channels = connection.subscribed_channels
                if channel_name in subscribed_channels:
                    subscribed_channels.remove(channel_name)
                    connection.subscribed_channels = subscribed_channels
                    connection.save()
            
            return True
        except Exception as e:
            logger.error(f"Error unsubscribing from channel: {str(e)}")
            return False
    
    @database_sync_to_async
    def acknowledge_notification(self, notification_id):
        """Acknowledge a notification"""
        try:
            notification = RealTimeNotification.objects.get(
                id=notification_id,
                recipient=self.user
            )
            notification.acknowledged_at = timezone.now()
            notification.save()
            return True
        except RealTimeNotification.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Error acknowledging notification: {str(e)}")
            return False
    
    @database_sync_to_async
    def dismiss_notification(self, notification_id):
        """Dismiss a notification"""
        try:
            notification = RealTimeNotification.objects.get(
                id=notification_id,
                recipient=self.user
            )
            notification.dismissed_at = timezone.now()
            notification.save()
            return True
        except RealTimeNotification.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Error dismissing notification: {str(e)}")
            return False
    
    @database_sync_to_async
    def update_heartbeat(self):
        """Update connection heartbeat"""
        try:
            WebSocketConnection.objects.filter(
                connection_id=self.connection_id
            ).update(last_heartbeat=timezone.now())
            return True
        except Exception as e:
            logger.error(f"Error updating heartbeat: {str(e)}")
            return False
    
    @database_sync_to_async
    def get_recent_notifications(self, limit=10, unread_only=False):
        """Get recent notifications for user"""
        try:
            queryset = RealTimeNotification.objects.filter(recipient=self.user)
            
            if unread_only:
                queryset = queryset.filter(read_at__isnull=True)
            
            notifications = queryset.order_by('-sent_at')[:limit]
            
            return [{
                'id': notification.id,
                'type': notification.notification_type,
                'title': notification.title,
                'message': notification.message,
                'priority': notification.priority,
                'data': notification.data,
                'sent_at': notification.sent_at.isoformat(),
                'read_at': notification.read_at.isoformat() if notification.read_at else None,
                'acknowledged_at': notification.acknowledged_at.isoformat() if notification.acknowledged_at else None,
                'dismissed_at': notification.dismissed_at.isoformat() if notification.dismissed_at else None,
                'requires_acknowledgment': notification.requires_acknowledgment,
                'auto_dismiss_seconds': notification.auto_dismiss_seconds,
            } for notification in notifications]
        except Exception as e:
            logger.error(f"Error getting recent notifications: {str(e)}")
            return []






