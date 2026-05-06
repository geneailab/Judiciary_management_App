from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from datetime import datetime, timedelta

def detect_scheduling_conflicts(hearing):
    """
    Detect scheduling conflicts for a hearing
    """
    from .models import SchedulingConflict, Hearing
    
    conflicts = []
    
    # Check for judge availability conflicts
    judge_conflicts = Hearing.objects.filter(
        judge=hearing.judge,
        scheduled_date=hearing.scheduled_date,
        start_time__lt=hearing.end_time,
        end_time__gt=hearing.start_time,
        status__in=['scheduled', 'in_progress']
    ).exclude(id=hearing.id)
    
    for conflict_hearing in judge_conflicts:
        conflict = SchedulingConflict.objects.create(
            conflict_type='judge_unavailable',
            hearing1=hearing,
            hearing2=conflict_hearing,
            description=f'Judge {hearing.judge.get_full_name()} has overlapping hearings',
            status='detected'
        )
        conflicts.append(conflict)
    
    # Check for courtroom conflicts
    if hearing.courtroom:
        courtroom_conflicts = Hearing.objects.filter(
            courtroom=hearing.courtroom,
            scheduled_date=hearing.scheduled_date,
            start_time__lt=hearing.end_time,
            end_time__gt=hearing.start_time,
            status__in=['scheduled', 'in_progress']
        ).exclude(id=hearing.id)
        
        for conflict_hearing in courtroom_conflicts:
            conflict = SchedulingConflict.objects.create(
                conflict_type='courtroom_unavailable',
                hearing1=hearing,
                hearing2=conflict_hearing,
                description=f'Courtroom {hearing.courtroom.name} is already booked',
                status='detected'
            )
            conflicts.append(conflict)
    
    return conflicts

def send_hearing_notifications(hearing):
    """
    Send notifications for hearing events
    """
    from notifications.services import NotificationService
    from notifications.models import NotificationTemplate
    
    notification_service = NotificationService()
    
    # Get notification template
    template = NotificationTemplate.objects.filter(
        notification_type='hearing_scheduled',
        is_active=True
    ).first()
    
    if not template:
        return
    
    context = {
        'case_number': hearing.case.case_number if hearing.case else 'N/A',
        'hearing_type': hearing.hearing_type.name,
        'hearing_date': hearing.scheduled_date.strftime('%Y-%m-%d'),
        'hearing_time': hearing.start_time.strftime('%H:%M'),
        'courtroom': hearing.courtroom.name if hearing.courtroom else 'TBD',
        'court_name': hearing.courtroom.court.name if hearing.courtroom else 'TBD'
    }
    
    # Notify judge
    if hearing.judge:
        notification_service.create_notification(
            template=template,
            recipient=hearing.judge,
            context=context,
            content_object=hearing
        )
    
    # Notify case parties
    if hearing.case:
        for party in hearing.case.parties.all():
            if party.lawyer:
                notification_service.create_notification(
                    template=template,
                    recipient=party.lawyer.user,
                    context=context,
                    content_object=hearing
                )
    
    # Notify hearing attendees
    for attendee in hearing.attendees.all():
        notification_service.create_notification(
            template=template,
            recipient=attendee.user,
            context=context,
            content_object=hearing
        )

def check_judge_availability(judge, date, start_time, end_time):
    """
    Check if judge is available for a specific time slot
    """
    from .models import JudgeAvailability, Hearing
    
    # Check judge availability
    availability = JudgeAvailability.objects.filter(
        judge=judge,
        date=date,
        status='available'
    ).first()
    
    if not availability:
        return False, "Judge is not available on this date"
    
    # Check if time slot is within availability
    if start_time < availability.start_time or end_time > availability.end_time:
        return False, "Time slot is outside judge's availability"
    
    # Check for existing hearings
    existing_hearings = Hearing.objects.filter(
        judge=judge,
        scheduled_date=date,
        start_time__lt=end_time,
        end_time__gt=start_time,
        status__in=['scheduled', 'in_progress']
    )
    
    if existing_hearings.exists():
        return False, "Judge has overlapping hearings"
    
    return True, "Judge is available"

def check_courtroom_availability(courtroom, date, start_time, end_time):
    """
    Check if courtroom is available for a specific time slot
    """
    from .models import CourtRoomBooking, Hearing
    
    # Check existing bookings
    existing_bookings = CourtRoomBooking.objects.filter(
        courtroom=courtroom,
        date=date,
        start_time__lt=end_time,
        end_time__gt=start_time,
        status='confirmed'
    )
    
    if existing_bookings.exists():
        return False, "Courtroom is already booked"
    
    # Check for existing hearings
    existing_hearings = Hearing.objects.filter(
        courtroom=courtroom,
        scheduled_date=date,
        start_time__lt=end_time,
        end_time__gt=start_time,
        status__in=['scheduled', 'in_progress']
    )
    
    if existing_hearings.exists():
        return False, "Courtroom has overlapping hearings"
    
    return True, "Courtroom is available"
