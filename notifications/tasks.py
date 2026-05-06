from celery import shared_task
from django.utils import timezone
from django.db import transaction
import logging

from .models import NotificationQueue, Notification, NotificationBatch
from .services import NotificationService
from .realtime_service import RealTimeNotificationService

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def process_notification_queue(self, batch_size: int = 100):
    """Process notifications from the queue"""
    try:
        notification_service = NotificationService()
        processed_count = 0
        success_count = 0
        failed_count = 0
        
        # Get notifications ready for processing
        queue_items = NotificationQueue.objects.filter(
            scheduled_for__lte=timezone.now(),
            attempts__lt=3
        ).select_related('notification').order_by('-priority', 'scheduled_for')[:batch_size]
        
        if not queue_items:
            logger.info("No notifications to process")
            return {'processed_count': 0, 'success_count': 0, 'failed_count': 0}
        
        logger.info(f"Processing {len(queue_items)} notifications")
        
        for queue_item in queue_items:
            try:
                notification = queue_item.notification
                success = notification_service.send_notification(notification)
                
                if success:
                    success_count += 1
                else:
                    failed_count += 1
                
                queue_item.delete()
                processed_count += 1
                
            except Exception as e:
                failed_count += 1
                logger.error(f"Error processing notification {queue_item.notification.id}: {str(e)}")
                
                queue_item.attempts += 1
                queue_item.last_attempt = timezone.now()
                queue_item.save()
        
        return {
            'processed_count': processed_count,
            'success_count': success_count,
            'failed_count': failed_count
        }
        
    except Exception as e:
        logger.error(f"Notification queue processing failed: {str(e)}")
        raise self.retry(countdown=60, exc=e)

@shared_task(bind=True, max_retries=3)
def send_batch_notifications(self, batch_id: int):
    """Send a batch of notifications"""
    try:
        notification_service = NotificationService()
        
        with transaction.atomic():
            batch = NotificationBatch.objects.select_for_update().get(id=batch_id)
            
            if batch.status in ['completed', 'failed']:
                return {'status': batch.status}
            
            batch.status = 'sending'
            batch.save()
            
            result = notification_service.send_batch(batch)
            logger.info(f"Batch {batch_id} processed: {result}")
            return result
            
    except NotificationBatch.DoesNotExist:
        logger.error(f"Batch {batch_id} not found")
        raise
    except Exception as e:
        logger.error(f"Batch processing failed for batch {batch_id}: {str(e)}")
        raise self.retry(countdown=300, exc=e)

@shared_task(bind=True, max_retries=3)
def send_real_time_notification(
    self,
    recipient_id: int,
    notification_type: str,
    title: str,
    message: str,
    data: dict = None,
    priority: str = 'normal'
):
    """Send a real-time notification"""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        recipient = User.objects.get(id=recipient_id)
        realtime_service = RealTimeNotificationService()
        
        notification = realtime_service.send_notification(
            recipient=recipient,
            notification_type=notification_type,
            title=title,
            message=message,
            data=data,
            priority=priority
        )
        
        return {'notification_id': notification.id, 'status': 'sent'}
        
    except User.DoesNotExist:
        logger.error(f"User {recipient_id} not found")
        raise
    except Exception as e:
        logger.error(f"Real-time notification failed: {str(e)}")
        raise self.retry(countdown=60, exc=e)
