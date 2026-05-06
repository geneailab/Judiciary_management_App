from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from notifications.models import NotificationQueue, Notification
from notifications.services import NotificationService
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Process pending notifications from the queue'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of notifications to process in each batch'
        )
        parser.add_argument(
            '--max-retries',
            type=int,
            default=3,
            help='Maximum number of retry attempts for failed notifications'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be processed without actually sending'
        )
    
    def handle(self, *args, **options):
        batch_size = options['batch_size']
        max_retries = options['max_retries']
        dry_run = options['dry_run']
        
        self.stdout.write(
            self.style.SUCCESS(f'Starting notification processing (batch_size={batch_size}, max_retries={max_retries})')
        )
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No notifications will be sent'))
        
        notification_service = NotificationService()
        processed_count = 0
        success_count = 0
        failed_count = 0
        
        try:
            while True:
                # Get notifications ready for processing
                queue_items = NotificationQueue.objects.filter(
                    scheduled_for__lte=timezone.now(),
                    attempts__lt=max_retries
                ).select_related('notification').order_by('-priority', 'scheduled_for')[:batch_size]
                
                if not queue_items:
                    self.stdout.write('No more notifications to process')
                    break
                
                self.stdout.write(f'Processing {len(queue_items)} notifications...')
                
                for queue_item in queue_items:
                    try:
                        notification = queue_item.notification
                        
                        if dry_run:
                            self.stdout.write(
                                f'[DRY RUN] Would send notification {notification.id} to {notification.recipient.email}'
                            )
                            success_count += 1
                        else:
                            # Process the notification
                            success = notification_service.send_notification(notification)
                            
                            if success:
                                success_count += 1
                                self.stdout.write(
                                    self.style.SUCCESS(f'✓ Sent notification {notification.id} to {notification.recipient.email}')
                                )
                            else:
                                failed_count += 1
                                self.stdout.write(
                                    self.style.ERROR(f'✗ Failed to send notification {notification.id} to {notification.recipient.email}')
                                )
                        
                        # Remove from queue
                        queue_item.delete()
                        processed_count += 1
                        
                    except Exception as e:
                        failed_count += 1
                        logger.error(f'Error processing notification {queue_item.notification.id}: {str(e)}')
                        self.stdout.write(
                            self.style.ERROR(f'✗ Error processing notification {queue_item.notification.id}: {str(e)}')
                        )
                        
                        # Increment retry count
                        queue_item.attempts += 1
                        queue_item.last_attempt = timezone.now()
                        
                        # Calculate next retry time (exponential backoff)
                        if queue_item.attempts < max_retries:
                            retry_delay = min(300 * (2 ** (queue_item.attempts - 1)), 3600)  # Max 1 hour
                            queue_item.next_attempt = timezone.now() + timezone.timedelta(seconds=retry_delay)
                        
                        queue_item.save()
                
                # Commit transaction
                transaction.commit()
                
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('\nProcessing interrupted by user'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Processing failed: {str(e)}'))
            logger.error(f'Notification processing failed: {str(e)}')
        
        # Summary
        self.stdout.write('\n' + '='*50)
        self.stdout.write(self.style.SUCCESS('PROCESSING SUMMARY'))
        self.stdout.write('='*50)
        self.stdout.write(f'Total processed: {processed_count}')
        self.stdout.write(f'Successful: {success_count}')
        self.stdout.write(f'Failed: {failed_count}')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('This was a dry run - no actual notifications were sent'))
        
        self.stdout.write(self.style.SUCCESS('Processing completed'))
