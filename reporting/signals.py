from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from .models import AnalyticsEvent
from cases.models import Case
from documents.models import Document
from scheduling.models import Hearing

User = get_user_model()

@receiver(post_save, sender=Case)
def log_case_activity(sender, instance, created, **kwargs):
    """Log case creation and updates"""
    if created:
        AnalyticsEvent.objects.create(
            event_type='case_created',
            user=instance.created_by,
            content_object=instance,
            metadata={
                'case_number': instance.case_number,
                'case_type': instance.case_type.to_json() if hasattr(instance.case_type, 'to_json') else str(instance.case_type),
                'court': instance.court.name if instance.court else None
            }
        )
    else:
        AnalyticsEvent.objects.create(
            event_type='case_updated',
            user=getattr(instance, '_updated_by', None),
            content_object=instance,
            metadata={
                'case_number': instance.case_number,
                'status': instance.status
            }
        )

@receiver(post_save, sender=Document)
def log_document_activity(sender, instance, created, **kwargs):
    """Log document uploads"""
    if created:
        AnalyticsEvent.objects.create(
            event_type='document_uploaded',
            user=instance.uploaded_by,
            content_object=instance,
            metadata={
                'document_type': instance.document_type,
                'file_size': instance.file_size,
                'case_number': instance.case.case_number if instance.case else None
            }
        )

@receiver(post_save, sender=Hearing)
def log_hearing_activity(sender, instance, created, **kwargs):
    """Log hearing scheduling"""
    if created:
        AnalyticsEvent.objects.create(
            event_type='hearing_scheduled',
            user=instance.created_by,
            content_object=instance,
            metadata={
                'hearing_type': instance.hearing_type.name,
                'scheduled_date': instance.scheduled_date.isoformat(),
                'court': instance.courtroom.court.name if instance.courtroom else None,
                'case_number': instance.case.case_number if instance.case else None
            }
        )
