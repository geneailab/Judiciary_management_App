from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from .models import NotificationTemplate
from .services import NotificationService
from cases.models import Case
from scheduling.models import Hearing
from documents.models import Document
from efiling.models import EFiling

User = get_user_model()

@receiver(post_save, sender=Case)
def send_case_notifications(sender, instance, created, **kwargs):
    """Send notifications for case events"""
    notification_service = NotificationService()
    
    if created:
        # Notify case creation
        template = NotificationTemplate.objects.filter(
            notification_type='case_created',
            is_active=True
        ).first()
        
        if template:
            # Notify assigned judge
            if instance.assigned_judge:
                notification_service.create_notification(
                    template=template,
                    recipient=instance.assigned_judge.user,
                    context={
                        'case_number': instance.case_number,
                        'case_title': instance.title,
                        'case_type': instance.case_type.to_json() if hasattr(instance.case_type, 'to_json') else str(instance.case_type),
                        'court_name': instance.court.name if instance.court else 'N/A'
                    },
                    content_object=instance
                )
            
            # Notify parties
            for party in instance.parties.all():
                if party.lawyer and party.lawyer.user:
                    notification_service.create_notification(
                        template=template,
                        recipient=party.lawyer.user,
                        context={
                            'case_number': instance.case_number,
                            'case_title': instance.title,
                            'party_name': party.name,
                            'party_type': party.party_type
                        },
                        content_object=instance
                    )

@receiver(post_save, sender=Hearing)
def send_hearing_notifications(sender, instance, created, **kwargs):
    """Send notifications for hearing events"""
    notification_service = NotificationService()
    
    if created:
        # Notify hearing scheduled
        template = NotificationTemplate.objects.filter(
            notification_type='hearing_scheduled',
            is_active=True
        ).first()
        
        if template and instance.case:
            context = {
                'case_number': instance.case.case_number,
                'hearing_type': instance.hearing_type,
                'hearing_date': instance.scheduled_date.strftime('%Y-%m-%d %H:%M'),
                'courtroom': instance.courtroom.name if instance.courtroom else 'TBD',
                'court_name': instance.courtroom.court.name if instance.courtroom else 'TBD'
            }
            
            # Notify judge
            if instance.case.assigned_judge:
                notification_service.create_notification(
                    template=template,
                    recipient=instance.case.assigned_judge.user,
                    context=context,
                    content_object=instance
                )
            
            # Notify parties
            for party in instance.case.parties.all():
                if party.lawyer and party.lawyer.user:
                    notification_service.create_notification(
                        template=template,
                        recipient=party.lawyer.user,
                        context=context,
                        content_object=instance
                    )

@receiver(post_save, sender=Document)
def send_document_notifications(sender, instance, created, **kwargs):
    """Send notifications for document events"""
    if created:
        notification_service = NotificationService()
        
        template = NotificationTemplate.objects.filter(
            notification_type='document_filed',
            is_active=True
        ).first()
        
        if template and instance.case:
            context = {
                'case_number': instance.case.case_number,
                'document_title': instance.title,
                'document_type': instance.document_type,
                'uploaded_by': instance.uploaded_by.get_full_name()
            }
            
            # Notify assigned judge
            if instance.case.assigned_judge:
                notification_service.create_notification(
                    template=template,
                    recipient=instance.case.assigned_judge.user,
                    context=context,
                    content_object=instance
                )

@receiver(post_save, sender=User)
def create_notification_preferences(sender, instance, created, **kwargs):
    """Create default notification preferences for new users"""
    if created:
        from .models import NotificationPreference
        NotificationPreference.objects.get_or_create(user=instance)
