from django.core.mail import send_mail
from django.template import Template, Context
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q
from datetime import timedelta
import requests
import json
import logging
from typing import Dict, List, Optional, Any

from .models import (
    Notification, NotificationTemplate, NotificationPreference,
    NotificationBatch, NotificationChannel, NotificationQueue, NotificationLog
)

User = get_user_model()
logger = logging.getLogger(__name__)

class NotificationService:
    """Service for handling notification creation and delivery"""
    
    def create_notification(
        self,
        template: NotificationTemplate,
        recipient: User,
        context: Dict[str, Any] = None,
        priority: str = 'normal',
        scheduled_for: timezone.datetime = None,
        content_object: Any = None
    ) -> Notification:
        """Create a new notification"""
        
        if context is None:
            context = {}
        
        # Add default context variables
        context.update({
            'recipient_name': recipient.get_full_name(),
            'recipient_email': recipient.email,
            'site_name': getattr(settings, 'SITE_NAME', 'Judiciary Management System'),
            'site_url': getattr(settings, 'SITE_URL', 'http://localhost:8000'),
        })
        
        # Render templates
        subject = self._render_template(template.subject_template, context)
        message = self._render_template(template.body_template, context)
        html_content = self._render_template(template.html_template, context) if template.html_template else ''
        
        # Create notification
        notification = Notification.objects.create(
            recipient=recipient,
            template=template,
            subject=subject,
            message=message,
            html_content=html_content,
            priority=priority,
            channel=template.channel,
            scheduled_for=scheduled_for or timezone.now(),
            content_object=content_object
        )
        
        # Add to queue if not immediate
        if scheduled_for and scheduled_for > timezone.now():
            NotificationQueue.objects.create(
                notification=notification,
                priority=self._get_priority_score(priority),
                scheduled_for=scheduled_for
            )
        else:
            # Queue for immediate processing
            NotificationQueue.objects.create(
                notification=notification,
                priority=self._get_priority_score(priority),
                scheduled_for=timezone.now()
            )
        
        return notification
    
    def send_notification(self, notification: Notification) -> bool:
        """Send a single notification"""
        try:
            # Check user preferences
            if not self._should_send_notification(notification):
                notification.status = 'cancelled'
                notification.save()
                return False
            
            # Get channel configuration
            channel = NotificationChannel.objects.filter(
                channel_type=notification.channel,
                is_active=True
            ).first()
            
            if not channel:
                raise Exception(f"No active channel found for {notification.channel}")
            
            # Send based on channel type
            success = False
            if notification.channel == 'email':
                success = self._send_email(notification, channel)
            elif notification.channel == 'sms':
                success = self._send_sms(notification, channel)
            elif notification.channel == 'push':
                success = self._send_push(notification, channel)
            elif notification.channel == 'in_app':
                success = self._send_in_app(notification, channel)
            elif notification.channel == 'webhook':
                success = self._send_webhook(notification, channel)
            
            # Update notification status
            if success:
                notification.status = 'sent'
                notification.sent_at = timezone.now()
            else:
                notification.status = 'failed'
                notification.retry_count += 1
            
            notification.save()
            
            # Log the event
            NotificationLog.objects.create(
                notification=notification,
                event_type='sent' if success else 'failed',
                details={'success': success}
            )
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to send notification {notification.id}: {str(e)}")
            notification.status = 'failed'
            notification.error_message = str(e)
            notification.retry_count += 1
            notification.save()
            
            NotificationLog.objects.create(
                notification=notification,
                event_type='error',
                details={'error': str(e)}
            )
            
            return False
    
    def send_batch(self, batch: NotificationBatch) -> Dict[str, int]:
        """Send a batch of notifications"""
        batch.status = 'sending'
        batch.save()
        
        created_count = 0
        failed_count = 0
        
        try:
            # Get recipients
            if batch.recipients:
                recipients = User.objects.filter(id__in=batch.recipients)
            else:
                # Apply filters to get recipients
                recipients = self._apply_recipient_filters(batch.filters)
            
            batch.total_recipients = recipients.count()
            batch.save()
            
            # Create notifications for each recipient
            for recipient in recipients:
                try:
                    context = {
                        'batch_name': batch.name,
                        'recipient_name': recipient.get_full_name(),
                        'recipient_email': recipient.email,
                    }
                    
                    notification = self.create_notification(
                        template=batch.template,
                        recipient=recipient,
                        context=context,
                        scheduled_for=batch.scheduled_for
                    )
                    
                    # Override content if specified
                    if batch.subject_override:
                        notification.subject = self._render_template(batch.subject_override, context)
                    if batch.message_override:
                        notification.message = self._render_template(batch.message_override, context)
                    
                    notification.save()
                    created_count += 1
                    
                except Exception as e:
                    logger.error(f"Failed to create notification for user {recipient.id}: {str(e)}")
                    failed_count += 1
            
            batch.status = 'completed' if failed_count == 0 else 'failed'
            batch.save()
            
            return {
                'total_recipients': batch.total_recipients,
                'created_count': created_count,
                'failed_count': failed_count,
                'queued_notifications': created_count
            }
            
        except Exception as e:
            logger.error(f"Failed to send batch {batch.id}: {str(e)}")
            batch.status = 'failed'
            batch.save()
            raise e
    
    def create_bulk_notifications(
        self,
        template_id: int,
        recipient_ids: List[int],
        subject_override: str = None,
        message_override: str = None,
        scheduled_for: timezone.datetime = None,
        priority: str = 'normal',
        metadata: Dict[str, Any] = None,
        created_by: User = None
    ) -> Dict[str, Any]:
        """Create bulk notifications"""
        
        template = NotificationTemplate.objects.get(id=template_id)
        recipients = User.objects.filter(id__in=recipient_ids)
        
        # Create batch record
        batch = NotificationBatch.objects.create(
            name=f"Bulk notification - {timezone.now().strftime('%Y-%m-%d %H:%M')}",
            template=template,
            recipients=recipient_ids,
            subject_override=subject_override,
            message_override=message_override,
            scheduled_for=scheduled_for,
            created_by=created_by,
            total_recipients=recipients.count()
        )
        
        created_count = 0
        failed_count = 0
        
        for recipient in recipients:
            try:
                context = metadata or {}
                context.update({
                    'recipient_name': recipient.get_full_name(),
                    'recipient_email': recipient.email,
                })
                
                notification = self.create_notification(
                    template=template,
                    recipient=recipient,
                    context=context,
                    priority=priority,
                    scheduled_for=scheduled_for
                )
                
                created_count += 1
                
            except Exception as e:
                logger.error(f"Failed to create bulk notification for user {recipient.id}: {str(e)}")
                failed_count += 1
        
        return {
            'created_count': created_count,
            'failed_count': failed_count,
            'batch_id': batch.id
        }
    
    def test_channel(self, channel: NotificationChannel) -> bool:
        """Test a notification channel"""
        try:
            if channel.channel_type == 'email':
                return self._test_email_channel(channel)
            elif channel.channel_type == 'sms':
                return self._test_sms_channel(channel)
            elif channel.channel_type == 'push':
                return self._test_push_channel(channel)
            elif channel.channel_type == 'webhook':
                return self._test_webhook_channel(channel)
            return True
        except Exception as e:
            logger.error(f"Channel test failed for {channel.name}: {str(e)}")
            return False
    
    # Private helper methods
    
    def _render_template(self, template_string: str, context: Dict[str, Any]) -> str:
        """Render a template string with context"""
        if not template_string:
            return ''
        
        template = Template(template_string)
        return template.render(Context(context))
    
    def _get_priority_score(self, priority: str) -> int:
        """Convert priority string to numeric score"""
        priority_scores = {
            'low': 1,
            'normal': 5,
            'high': 10,
            'urgent': 20
        }
        return priority_scores.get(priority, 5)
    
    def _should_send_notification(self, notification: Notification) -> bool:
        """Check if notification should be sent based on user preferences"""
        try:
            preferences = notification.recipient.notification_preferences
        except NotificationPreference.DoesNotExist:
            # Create default preferences
            preferences = NotificationPreference.objects.create(
                user=notification.recipient
            )
        
        # Check channel preferences
        if notification.channel == 'email':
            if not self._check_email_preferences(notification, preferences):
                return False
        elif notification.channel == 'sms':
            if not preferences.sms_enabled:
                return False
        elif notification.channel == 'push':
            if not preferences.push_enabled:
                return False
        elif notification.channel == 'in_app':
            if not preferences.in_app_enabled:
                return False
        
        # Check quiet hours
        if self._is_quiet_hours(preferences):
            if notification.priority not in ['high', 'urgent']:
                return False
        
        return True
    
    def _check_email_preferences(self, notification: Notification, preferences: NotificationPreference) -> bool:
        """Check email-specific preferences"""
        notification_type = notification.template.notification_type
        
        if notification_type in ['case_created', 'case_updated', 'case_assigned']:
            return preferences.email_case_updates
        elif notification_type in ['hearing_scheduled', 'hearing_reminder', 'hearing_cancelled']:
            return preferences.email_hearing_reminders
        elif notification_type in ['document_filed', 'document_approved', 'document_rejected']:
            return preferences.email_document_notifications
        elif notification_type in ['court_announcement', 'system_maintenance']:
            return preferences.email_system_announcements
        
        return True
    
    def _is_quiet_hours(self, preferences: NotificationPreference) -> bool:
        """Check if current time is within quiet hours"""
        if not preferences.quiet_hours_start or not preferences.quiet_hours_end:
            return False
        
        now = timezone.now().time()
        start = preferences.quiet_hours_start
        end = preferences.quiet_hours_end
        
        if start <= end:
            return start <= now <= end
        else:  # Quiet hours span midnight
            return now >= start or now <= end
    
    def _send_email(self, notification: Notification, channel: NotificationChannel) -> bool:
        """Send email notification"""
        try:
            send_mail(
                subject=notification.subject,
                message=notification.message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notification.recipient.email],
                html_message=notification.html_content or None,
                fail_silently=False
            )
            return True
        except Exception as e:
            logger.error(f"Email send failed: {str(e)}")
            return False
    
    def _send_sms(self, notification: Notification, channel: NotificationChannel) -> bool:
        """Send SMS notification"""
        # Implementation depends on SMS provider (Twilio, etc.)
        # This is a placeholder implementation
        try:
            preferences = notification.recipient.notification_preferences
            if not preferences.phone_number:
                return False
            
            # Placeholder for SMS sending logic
            logger.info(f"SMS sent to {preferences.phone_number}: {notification.message}")
            return True
        except Exception as e:
            logger.error(f"SMS send failed: {str(e)}")
            return False
    
    def _send_push(self, notification: Notification, channel: NotificationChannel) -> bool:
        """Send push notification"""
        # Implementation depends on push service (FCM, APNS, etc.)
        # This is a placeholder implementation
        try:
            logger.info(f"Push notification sent to {notification.recipient.email}: {notification.subject}")
            return True
        except Exception as e:
            logger.error(f"Push notification send failed: {str(e)}")
            return False
    
    def _send_in_app(self, notification: Notification, channel: NotificationChannel) -> bool:
        """Send in-app notification (just mark as sent since it's stored in DB)"""
        return True
    
    def _send_webhook(self, notification: Notification, channel: NotificationChannel) -> bool:
        """Send webhook notification"""
        try:
            webhook_url = channel.webhook_url
            if not webhook_url:
                return False
            
            payload = {
                'notification_id': notification.id,
                'recipient': notification.recipient.email,
                'subject': notification.subject,
                'message': notification.message,
                'timestamp': notification.created_at.isoformat(),
                'priority': notification.priority
            }
            
            response = requests.post(webhook_url, json=payload, timeout=30)
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Webhook send failed: {str(e)}")
            return False
    
    def _apply_recipient_filters(self, filters: Dict[str, Any]) -> 'QuerySet[User]':
        """Apply filters to get recipient list"""
        queryset = User.objects.filter(is_active=True)
        
        if 'roles' in filters:
            queryset = queryset.filter(role__in=filters['roles'])
        
        if 'courts' in filters:
            queryset = queryset.filter(
                Q(judge__court__in=filters['courts']) |
                Q(clerk__court__in=filters['courts'])
            )
        
        return queryset
    
    def _test_email_channel(self, channel: NotificationChannel) -> bool:
        """Test email channel configuration"""
        try:
            send_mail(
                subject='Test Email',
                message='This is a test email from the notification system.',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.DEFAULT_FROM_EMAIL],
                fail_silently=False
            )
            return True
        except Exception:
            return False
    
    def _test_sms_channel(self, channel: NotificationChannel) -> bool:
        """Test SMS channel configuration"""
        # Placeholder for SMS testing
        return True
    
    def _test_push_channel(self, channel: NotificationChannel) -> bool:
        """Test push notification channel configuration"""
        # Placeholder for push notification testing
        return True
    
    def _test_webhook_channel(self, channel: NotificationChannel) -> bool:
        """Test webhook channel configuration"""
        try:
            if not channel.webhook_url:
                return False
            
            test_payload = {'test': True, 'timestamp': timezone.now().isoformat()}
            response = requests.post(channel.webhook_url, json=test_payload, timeout=10)
            return response.status_code == 200
        except Exception:
            return False
