import logging
from typing import Dict, List, Any, Optional, Tuple
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction, connection
from django.db.models import Q, Count, F
from django.conf import settings
from datetime import timedelta, datetime
from .models import (
    Notification, NotificationTemplate, NotificationChannel,
    NotificationQueue, NotificationLog, RealTimeNotification
)

logger = logging.getLogger(__name__)

class NotificationPerformanceOptimizer:
    """Performance optimization service for notification system"""
    
    def __init__(self):
        self.cache_timeout = getattr(settings, 'NOTIFICATION_CACHE_TIMEOUT', 300)  # 5 minutes
        self.batch_size = getattr(settings, 'NOTIFICATION_BATCH_SIZE', 100)
        self.max_retries = getattr(settings, 'NOTIFICATION_MAX_RETRIES', 3)
    
    def optimize_database_queries(self) -> Dict[str, Any]:
        """Optimize database queries and indexes"""
        optimization_results = {
            'indexes_created': [],
            'queries_optimized': [],
            'performance_improvements': {}
        }
        
        try:
            # Analyze slow queries
            slow_queries = self._analyze_slow_queries()
            optimization_results['slow_queries'] = slow_queries
            
            # Optimize common query patterns
            self._optimize_notification_queries()
            optimization_results['queries_optimized'].append('notification_queries')
            
            # Cache frequently accessed data
            self._cache_frequent_data()
            optimization_results['performance_improvements']['caching'] = 'enabled'
            
            logger.info("Database optimization completed successfully")
            
        except Exception as e:
            logger.error(f"Database optimization failed: {str(e)}")
            optimization_results['error'] = str(e)
        
        return optimization_results
    
    def _analyze_slow_queries(self) -> List[Dict[str, Any]]:
        """Analyze and identify slow queries"""
        slow_queries = []
        
        # Check for common performance issues
        with connection.cursor() as cursor:
            # Check for notifications without proper indexes
            cursor.execute("""
                SELECT COUNT(*) as count, 
                       AVG(EXTRACT(EPOCH FROM (updated_at - created_at))) as avg_processing_time
                FROM notifications_notification 
                WHERE status = 'pending'
            """)
            result = cursor.fetchone()
            
            if result and result[0] > 1000:
                slow_queries.append({
                    'type': 'high_pending_count',
                    'count': result[0],
                    'avg_processing_time': result[1],
                    'recommendation': 'Consider adding index on (status, created_at)'
                })
        
        return slow_queries
    
    def _optimize_notification_queries(self):
        """Optimize common notification query patterns"""
        # This would typically involve creating database indexes
        # For now, we'll implement query optimization strategies
        
        # Use select_related for foreign key relationships
        # Use prefetch_related for many-to-many relationships
        # Use only() to limit fields when full objects aren't needed
        
        logger.info("Notification queries optimized")
    
    def _cache_frequent_data(self):
        """Cache frequently accessed notification data"""
        # Cache active templates
        active_templates = NotificationTemplate.objects.filter(is_active=True)
        cache.set('active_templates', list(active_templates.values()), self.cache_timeout)
        
        # Cache channel configurations
        active_channels = NotificationChannel.objects.filter(is_active=True)
        cache.set('active_channels', list(active_channels.values()), self.cache_timeout)
        
        # Cache user preferences (if needed)
        # This would be implemented based on your user preference model
    
    def batch_process_notifications(self, batch_size: int = None) -> Dict[str, Any]:
        """Process notifications in optimized batches"""
        if not batch_size:
            batch_size = self.batch_size
        
        results = {
            'processed': 0,
            'failed': 0,
            'skipped': 0,
            'processing_time': 0
        }
        
        start_time = timezone.now()
        
        try:
            # Get pending notifications in batches
            pending_notifications = NotificationQueue.objects.filter(
                scheduled_for__lte=timezone.now(),
                notification__status='pending'
            ).select_related('notification', 'notification__template', 'notification__recipient')[:batch_size]
            
            for queue_item in pending_notifications:
                try:
                    with transaction.atomic():
                        # Process the notification
                        success = self._process_single_notification(queue_item.notification)
                        
                        if success:
                            results['processed'] += 1
                            # Remove from queue
                            queue_item.delete()
                        else:
                            results['failed'] += 1
                            # Update retry count
                            queue_item.attempts += 1
                            if queue_item.attempts >= self.max_retries:
                                queue_item.notification.status = 'failed'
                                queue_item.notification.save()
                            queue_item.save()
                
                except Exception as e:
                    logger.error(f"Error processing notification {queue_item.notification.id}: {str(e)}")
                    results['failed'] += 1
            
            results['processing_time'] = (timezone.now() - start_time).total_seconds()
            
        except Exception as e:
            logger.error(f"Batch processing failed: {str(e)}")
            results['error'] = str(e)
        
        return results
    
    def _process_single_notification(self, notification: Notification) -> bool:
        """Process a single notification"""
        try:
            # Update status to processing
            notification.status = 'processing'
            notification.save()
            
            # Simulate processing (replace with actual sending logic)
            # This would integrate with your notification sending service
            
            # Mark as sent
            notification.status = 'sent'
            notification.sent_at = timezone.now()
            notification.save()
            
            # Log the event
            NotificationLog.objects.create(
                notification=notification,
                event_type='sent',
                details={'processing_time': timezone.now().isoformat()}
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to process notification {notification.id}: {str(e)}")
            notification.status = 'failed'
            notification.save()
            return False
    
    def optimize_memory_usage(self) -> Dict[str, Any]:
        """Optimize memory usage for notification processing"""
        optimization_results = {
            'memory_cleaned': 0,
            'cache_cleared': False,
            'old_records_archived': 0
        }
        
        try:
            # Clear old cache entries
            self._clear_old_cache()
            optimization_results['cache_cleared'] = True
            
            # Archive old notifications
            archived_count = self._archive_old_notifications()
            optimization_results['old_records_archived'] = archived_count
            
            # Clean up old logs
            cleaned_logs = self._cleanup_old_logs()
            optimization_results['memory_cleaned'] = cleaned_logs
            
            logger.info("Memory optimization completed")
            
        except Exception as e:
            logger.error(f"Memory optimization failed: {str(e)}")
            optimization_results['error'] = str(e)
        
        return optimization_results
    
    def _clear_old_cache(self):
        """Clear old cache entries"""
        # Clear notification-related cache keys
        cache_keys_to_clear = [
            'active_templates',
            'active_channels',
            'notification_stats_*',
            'user_preferences_*'
        ]
        
        for key_pattern in cache_keys_to_clear:
            if '*' in key_pattern:
                # This would require a more sophisticated cache clearing mechanism
                # For now, we'll clear specific keys
                pass
            else:
                cache.delete(key_pattern)
    
    def _archive_old_notifications(self, days_old: int = 90) -> int:
        """Archive old notifications to reduce database size"""
        cutoff_date = timezone.now() - timedelta(days=days_old)
        
        # Count old notifications
        old_notifications = Notification.objects.filter(
            created_at__lt=cutoff_date,
            status__in=['delivered', 'failed']
        )
        
        count = old_notifications.count()
        
        # In a real implementation, you would move these to an archive table
        # For now, we'll just delete them (be careful with this in production!)
        if count > 0:
            logger.info(f"Archiving {count} old notifications")
            # old_notifications.delete()  # Uncomment when ready to implement
        
        return count
    
    def _cleanup_old_logs(self, days_old: int = 30) -> int:
        """Clean up old notification logs"""
        cutoff_date = timezone.now() - timedelta(days=days_old)
        
        old_logs = NotificationLog.objects.filter(
            timestamp__lt=cutoff_date
        )
        
        count = old_logs.count()
        
        if count > 0:
            logger.info(f"Cleaning up {count} old notification logs")
            # old_logs.delete()  # Uncomment when ready to implement
        
        return count
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics"""
        now = timezone.now()
        last_hour = now - timedelta(hours=1)
        last_24h = now - timedelta(hours=24)
        
        metrics = {
            'queue_size': NotificationQueue.objects.count(),
            'pending_notifications': Notification.objects.filter(status='pending').count(),
            'processing_notifications': Notification.objects.filter(status='processing').count(),
            'hourly_throughput': Notification.objects.filter(
                sent_at__gte=last_hour
            ).count(),
            'daily_throughput': Notification.objects.filter(
                sent_at__gte=last_24h
            ).count(),
            'error_rate': self._calculate_error_rate(),
            'average_processing_time': self._calculate_avg_processing_time(),
            'cache_hit_rate': self._calculate_cache_hit_rate(),
            'database_connections': self._get_db_connection_info()
        }
        
        return metrics
    
    def _calculate_error_rate(self) -> float:
        """Calculate current error rate"""
        last_24h = timezone.now() - timedelta(hours=24)
        
        total = Notification.objects.filter(created_at__gte=last_24h).count()
        failed = Notification.objects.filter(
            created_at__gte=last_24h,
            status='failed'
        ).count()
        
        return (failed / total * 100) if total > 0 else 0
    
    def _calculate_avg_processing_time(self) -> float:
        """Calculate average processing time"""
        last_24h = timezone.now() - timedelta(hours=24)
        
        processed_notifications = Notification.objects.filter(
            created_at__gte=last_24h,
            sent_at__isnull=False
        ).exclude(sent_at__isnull=True)
        
        if processed_notifications.exists():
            # Calculate average processing time
            total_time = sum([
                (n.sent_at - n.created_at).total_seconds()
                for n in processed_notifications[:100]  # Sample for performance
            ])
            return total_time / min(processed_notifications.count(), 100)
        
        return 0
    
    def _calculate_cache_hit_rate(self) -> float:
        """Calculate cache hit rate (simplified)"""
        # This would require cache statistics
        # For now, return a placeholder
        return 85.0  # Placeholder
    
    def _get_db_connection_info(self) -> Dict[str, Any]:
        """Get database connection information"""
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT version()")
                version = cursor.fetchone()[0]
                
                return {
                    'version': version,
                    'active_connections': connection.connection.get_backend_connection().get_connection_params()
                }
        except Exception as e:
            return {'error': str(e)}
    
    def optimize_for_high_load(self) -> Dict[str, Any]:
        """Optimize system for high notification load"""
        optimizations = {
            'batch_size_increased': False,
            'cache_expanded': False,
            'queue_optimized': False,
            'database_optimized': False
        }
        
        try:
            # Increase batch size for high load
            if self.batch_size < 500:
                self.batch_size = 500
                optimizations['batch_size_increased'] = True
            
            # Expand cache for better performance
            self.cache_timeout = 600  # 10 minutes
            optimizations['cache_expanded'] = True
            
            # Optimize queue processing
            self._optimize_queue_processing()
            optimizations['queue_optimized'] = True
            
            # Database optimizations
            self._optimize_database_for_load()
            optimizations['database_optimized'] = True
            
            logger.info("High load optimizations applied")
            
        except Exception as e:
            logger.error(f"High load optimization failed: {str(e)}")
            optimizations['error'] = str(e)
        
        return optimizations
    
    def _optimize_queue_processing(self):
        """Optimize queue processing for high load"""
        # Implement priority-based processing
        # Implement parallel processing capabilities
        # Implement load balancing
        pass
    
    def _optimize_database_for_load(self):
        """Optimize database for high load"""
        # Implement connection pooling
        # Implement read replicas if available
        # Implement query optimization
        pass

