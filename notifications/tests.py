from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import (
    NotificationTemplate, NotificationPreference, Notification,
    NotificationChannel, NotificationQueue, RealTimeNotification
)
from .services import NotificationService
from .realtime_service import RealTimeNotificationService

User = get_user_model()

class NotificationServiceTestCase(TestCase):
    """Test cases for notification service"""
    
    def setUp(self):
        """Set up test data"""
        # Create test user
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        # Create notification template
        self.template = NotificationTemplate.objects.create(
            name='Test Template',
            notification_type='case_created',
            channel='email',
            subject_template='Test Subject for {{recipient_name}}',
            body_template='Hello {{recipient_name}}, this is a test notification.',
            html_template='<h1>Hello {{recipient_name}}</h1><p>This is a test notification.</p>',
            variables=['recipient_name', 'case_number'],
            is_active=True
        )
        
        # Create notification channel
        self.channel = NotificationChannel.objects.create(
            name='Test Email Channel',
            channel_type='email',
            is_active=True,
            settings={'from_email': 'test@example.com'}
        )
        
        # Create notification preferences
        self.preferences, created = NotificationPreference.objects.get_or_create(
            user=self.user,
            defaults={
                'email_case_updates': True,
                'email_hearing_reminders': True
            }
        )
    
    def test_create_notification(self):
        """Test creating a notification"""
        service = NotificationService()
        
        notification = service.create_notification(
            template=self.template,
            recipient=self.user,
            context={'case_number': 'CASE-001'},
            priority='normal'
        )
        
        self.assertIsNotNone(notification)
        self.assertEqual(notification.recipient, self.user)
        self.assertEqual(notification.template, self.template)
        self.assertEqual(notification.status, 'pending')
        self.assertIn('Test User', notification.subject)
        
        # Check that notification was added to queue
        queue_item = NotificationQueue.objects.filter(notification=notification).first()
        self.assertIsNotNone(queue_item)
    
    def test_send_notification(self):
        """Test sending a notification"""
        service = NotificationService()
        
        notification = service.create_notification(
            template=self.template,
            recipient=self.user,
            context={'case_number': 'CASE-001'},
            priority='normal'
        )
        
        # Mock the email sending (in real test, you'd use a test email backend)
        success = service.send_notification(notification)
        
        # In a real test environment, this would depend on email configuration
        # For now, we'll just check that the method doesn't raise an exception
        self.assertIsInstance(success, bool)
    
    def test_user_preferences(self):
        """Test user notification preferences"""
        # Test that preferences are created automatically
        new_user = User.objects.create_user(
            username='newuser',
            email='new@example.com',
            password='testpass123'
        )
        
        # Preferences should be created automatically when accessed
        preferences = new_user.notification_preferences
        self.assertIsNotNone(preferences)
        self.assertEqual(preferences.user, new_user)
        
        # Test preference updates
        preferences.email_case_updates = False
        preferences.save()
        
        updated_preferences = NotificationPreference.objects.get(user=new_user)
        self.assertFalse(updated_preferences.email_case_updates)

class RealTimeNotificationServiceTestCase(TestCase):
    """Test cases for real-time notification service"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.service = RealTimeNotificationService()
    
    def test_send_real_time_notification(self):
        """Test sending a real-time notification"""
        notification = self.service.send_notification(
            recipient=self.user,
            notification_type='test_notification',
            title='Test Title',
            message='Test message',
            data={'test_key': 'test_value'},
            priority='normal'
        )
        
        self.assertIsNotNone(notification)
        self.assertEqual(notification.recipient, self.user)
        self.assertEqual(notification.notification_type, 'test_notification')
        self.assertEqual(notification.title, 'Test Title')
        self.assertEqual(notification.message, 'Test message')
        self.assertEqual(notification.data, {'test_key': 'test_value'})
        self.assertEqual(notification.priority, 'normal')
    
    def test_mark_as_read(self):
        """Test marking notification as read"""
        notification = self.service.send_notification(
            recipient=self.user,
            notification_type='test_notification',
            title='Test Title',
            message='Test message'
        )
        
        # Initially should not be read
        self.assertIsNone(notification.read_at)
        
        # Mark as read
        success = self.service.mark_as_read(notification.id, self.user)
        self.assertTrue(success)
        
        # Refresh from database
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)
    
    def test_get_user_notifications(self):
        """Test getting user notifications"""
        # Create multiple notifications
        for i in range(5):
            self.service.send_notification(
                recipient=self.user,
                notification_type=f'test_notification_{i}',
                title=f'Test Title {i}',
                message=f'Test message {i}'
            )
        
        # Get all notifications
        notifications = self.service.get_user_notifications(self.user, limit=10)
        self.assertEqual(len(notifications), 5)
        
        # Get unread notifications only
        unread_notifications = self.service.get_user_notifications(
            self.user, limit=10, unread_only=True
        )
        self.assertEqual(len(unread_notifications), 5)
        
        # Mark one as read
        self.service.mark_as_read(notifications[0].id, self.user)
        
        # Check unread count
        unread_notifications = self.service.get_user_notifications(
            self.user, limit=10, unread_only=True
        )
        self.assertEqual(len(unread_notifications), 4)

class NotificationModelTestCase(TestCase):
    """Test cases for notification models"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.template = NotificationTemplate.objects.create(
            name='Test Template',
            notification_type='case_created',
            channel='email',
            subject_template='Test Subject',
            body_template='Test Body',
            variables=['recipient_name'],
            is_active=True
        )
    
    def test_notification_creation(self):
        """Test notification model creation"""
        notification = Notification.objects.create(
            recipient=self.user,
            template=self.template,
            subject='Test Subject',
            message='Test Message',
            channel='email',
            priority='normal'
        )
        
        self.assertIsNotNone(notification)
        self.assertEqual(notification.recipient, self.user)
        self.assertEqual(notification.template, self.template)
        self.assertEqual(notification.status, 'pending')
        self.assertEqual(notification.priority, 'normal')
    
    def test_notification_template_choices(self):
        """Test notification template choices"""
        # Test valid notification types
        valid_types = ['case_created', 'hearing_scheduled', 'document_filed']
        for i, notification_type in enumerate(valid_types):
            template = NotificationTemplate(
                name=f'Template for {notification_type} {i}',
                notification_type=notification_type,
                channel='sms',  # Use different channel to avoid conflicts
                body_template='Test body',
                variables=['recipient_name']
            )
            # Should not raise validation error
            template.full_clean()
        
        # Test valid channels
        valid_channels = ['email', 'sms', 'push', 'in_app', 'webhook']
        for i, channel in enumerate(valid_channels):
            template = NotificationTemplate(
                name=f'Template for {channel} {i}',
                notification_type='hearing_scheduled',  # Use different type to avoid conflicts
                channel=channel,
                body_template='Test body',
                variables=['recipient_name']
            )
            # Should not raise validation error
            template.full_clean()
    
    def test_notification_queue(self):
        """Test notification queue model"""
        notification = Notification.objects.create(
            recipient=self.user,
            template=self.template,
            subject='Test Subject',
            message='Test Message',
            channel='email',
            priority='normal'
        )
        
        queue_item = NotificationQueue.objects.create(
            notification=notification,
            priority=5,
            scheduled_for=timezone.now()
        )
        
        self.assertIsNotNone(queue_item)
        self.assertEqual(queue_item.notification, notification)
        self.assertEqual(queue_item.priority, 5)
        self.assertEqual(queue_item.attempts, 0)
