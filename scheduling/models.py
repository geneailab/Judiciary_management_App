from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from datetime import datetime, timedelta
import uuid

User = get_user_model()

class HearingType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    estimated_duration = models.DurationField(default=timedelta(hours=1))  # Default 1 hour
    requires_jury = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.code} - {self.name}"

class JudgeAvailability(models.Model):
    AVAILABILITY_TYPES = [
        ('available', 'Available'),
        ('busy', 'Busy'),
        ('leave', 'On Leave'),
        ('sick', 'Sick Leave'),
        ('training', 'Training'),
        ('other', 'Other'),
    ]
    
    judge = models.ForeignKey(
        User, on_delete=models.CASCADE, 
        related_name='availability_schedule',
        limit_choices_to={'user_type': 'judge'}
    )
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=AVAILABILITY_TYPES, default='available')
    notes = models.TextField(blank=True)
    is_recurring = models.BooleanField(default=False)
    recurrence_pattern = models.JSONField(default=dict, blank=True)  # Store recurrence rules
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_availability')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['date', 'start_time']
        indexes = [
            models.Index(fields=['judge', 'date']),
            models.Index(fields=['date', 'status']),
        ]
    
    def __str__(self):
        return f"{self.judge.get_full_name()} - {self.date} ({self.get_status_display()})"
    
    def clean(self):
        if self.start_time >= self.end_time:
            raise ValidationError("Start time must be before end time")

class CourtRoomBooking(models.Model):
    BOOKING_STATUS = [
        ('tentative', 'Tentative'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
    ]
    
    courtroom = models.ForeignKey('courts.CourtRoom', on_delete=models.CASCADE, related_name='bookings')
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=BOOKING_STATUS, default='tentative')
    purpose = models.CharField(max_length=200)
    booked_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='courtroom_bookings')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['date', 'start_time']
        indexes = [
            models.Index(fields=['courtroom', 'date']),
            models.Index(fields=['date', 'status']),
        ]
    
    def __str__(self):
        return f"{self.courtroom} - {self.date} {self.start_time}-{self.end_time}"
    
    def clean(self):
        if self.start_time >= self.end_time:
            raise ValidationError("Start time must be before end time")
        
        # Check for overlapping bookings
        overlapping = CourtRoomBooking.objects.filter(
            courtroom=self.courtroom,
            date=self.date,
            status__in=['tentative', 'confirmed']
        ).exclude(pk=self.pk)
        
        for booking in overlapping:
            if (self.start_time < booking.end_time and self.end_time > booking.start_time):
                raise ValidationError(f"Courtroom is already booked from {booking.start_time} to {booking.end_time}")

class Hearing(models.Model):
    HEARING_STATUS = [
        ('scheduled', 'Scheduled'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('adjourned', 'Adjourned'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('postponed', 'Postponed'),
    ]
    
    HEARING_PRIORITY = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    hearing_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='hearings')
    hearing_type = models.ForeignKey(HearingType, on_delete=models.CASCADE)
    
    # Scheduling details
    scheduled_date = models.DateField()
    scheduled_start_time = models.TimeField()
    scheduled_end_time = models.TimeField()
    actual_start_time = models.TimeField(null=True, blank=True)
    actual_end_time = models.TimeField(null=True, blank=True)
    
    # Assignments
    judge = models.ForeignKey(
        User, on_delete=models.CASCADE, 
        related_name='scheduled_hearings',
        limit_choices_to={'user_type': 'judge'}
    )
    courtroom = models.ForeignKey('courts.CourtRoom', on_delete=models.CASCADE, related_name='hearings')
    clerk = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='clerk_hearings',
        limit_choices_to={'user_type': 'clerk'}
    )
    
    # Status and priority
    status = models.CharField(max_length=20, choices=HEARING_STATUS, default='scheduled')
    priority = models.CharField(max_length=10, choices=HEARING_PRIORITY, default='normal')
    
    # Additional details
    agenda = models.TextField(blank=True)
    special_requirements = models.TextField(blank=True)
    is_public = models.BooleanField(default=True)
    requires_interpreter = models.BooleanField(default=False)
    interpreter_language = models.CharField(max_length=100, blank=True)
    
    # Notifications
    notifications_sent = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)
    
    # Tracking
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_hearings')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Adjournment details
    adjournment_reason = models.TextField(blank=True)
    next_hearing_date = models.DateField(null=True, blank=True)
    
    class Meta:
        ordering = ['scheduled_date', 'scheduled_start_time']
        indexes = [
            models.Index(fields=['case', 'scheduled_date']),
            models.Index(fields=['judge', 'scheduled_date']),
            models.Index(fields=['courtroom', 'scheduled_date']),
            models.Index(fields=['status', 'scheduled_date']),
        ]
    
    def __str__(self):
        return f"{self.case.case_number} - {self.scheduled_date} {self.scheduled_start_time}"
    
    def clean(self):
        if self.scheduled_start_time >= self.scheduled_end_time:
            raise ValidationError("Start time must be before end time")
        
        # Check judge availability
        judge_available = JudgeAvailability.objects.filter(
            judge=self.judge,
            date=self.scheduled_date,
            start_time__lte=self.scheduled_start_time,
            end_time__gte=self.scheduled_end_time,
            status='available'
        ).exists()
        
        if not judge_available:
            raise ValidationError(f"Judge {self.judge.get_full_name()} is not available at the scheduled time")
    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        # Create courtroom booking if new hearing
        if is_new:
            CourtRoomBooking.objects.create(
                courtroom=self.courtroom,
                date=self.scheduled_date,
                start_time=self.scheduled_start_time,
                end_time=self.scheduled_end_time,
                status='confirmed',
                purpose=f"Hearing for {self.case.case_number}",
                booked_by=self.created_by
            )

class HearingAttendee(models.Model):
    ATTENDEE_TYPES = [
        ('plaintiff', 'Plaintiff'),
        ('defendant', 'Defendant'),
        ('lawyer', 'Lawyer'),
        ('witness', 'Witness'),
        ('expert', 'Expert Witness'),
        ('interpreter', 'Interpreter'),
        ('observer', 'Observer'),
        ('media', 'Media'),
        ('other', 'Other'),
    ]
    
    ATTENDANCE_STATUS = [
        ('invited', 'Invited'),
        ('confirmed', 'Confirmed'),
        ('declined', 'Declined'),
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('excused', 'Excused'),
    ]
    
    hearing = models.ForeignKey(Hearing, on_delete=models.CASCADE, related_name='attendees')
    attendee_type = models.CharField(max_length=20, choices=ATTENDEE_TYPES)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=15, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Attendance tracking
    attendance_status = models.CharField(max_length=20, choices=ATTENDANCE_STATUS, default='invited')
    arrival_time = models.TimeField(null=True, blank=True)
    departure_time = models.TimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    
    # Notifications
    notification_sent = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['hearing', 'user', 'attendee_type']
    
    def __str__(self):
        return f"{self.name} - {self.hearing}"

class HearingDocument(models.Model):
    hearing = models.ForeignKey(Hearing, on_delete=models.CASCADE, related_name='hearing_documents')
    document = models.ForeignKey('documents.Document', on_delete=models.CASCADE)
    is_required = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['hearing', 'document']
    
    def __str__(self):
        return f"{self.document.title} for {self.hearing}"

class CalendarEvent(models.Model):
    EVENT_TYPES = [
        ('hearing', 'Hearing'),
        ('meeting', 'Meeting'),
        ('training', 'Training'),
        ('leave', 'Leave'),
        ('other', 'Other'),
    ]
    
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES)
    
    # Date and time
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    is_all_day = models.BooleanField(default=False)
    
    # Associations
    hearing = models.OneToOneField(Hearing, on_delete=models.CASCADE, null=True, blank=True, related_name='calendar_event')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='calendar_events')
    
    # Recurrence
    is_recurring = models.BooleanField(default=False)
    recurrence_rule = models.JSONField(default=dict, blank=True)
    
    # Reminders
    reminder_minutes = models.PositiveIntegerField(default=30)  # Minutes before event
    reminder_sent = models.BooleanField(default=False)
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_events')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['start_datetime']
    
    def __str__(self):
        return f"{self.title} - {self.start_datetime}"
    
    def clean(self):
        if self.start_datetime >= self.end_datetime:
            raise ValidationError("Start time must be before end time")

class SchedulingConflict(models.Model):
    CONFLICT_TYPES = [
        ('judge_double_booking', 'Judge Double Booking'),
        ('courtroom_double_booking', 'Courtroom Double Booking'),
        ('lawyer_conflict', 'Lawyer Conflict'),
        ('resource_unavailable', 'Resource Unavailable'),
        ('other', 'Other'),
    ]
    
    CONFLICT_STATUS = [
        ('detected', 'Detected'),
        ('resolved', 'Resolved'),
        ('ignored', 'Ignored'),
    ]
    
    conflict_type = models.CharField(max_length=30, choices=CONFLICT_TYPES)
    status = models.CharField(max_length=20, choices=CONFLICT_STATUS, default='detected')
    
    # Related objects
    hearing1 = models.ForeignKey(Hearing, on_delete=models.CASCADE, related_name='conflicts_as_first')
    hearing2 = models.ForeignKey(Hearing, on_delete=models.CASCADE, related_name='conflicts_as_second', null=True, blank=True)
    
    description = models.TextField()
    resolution_notes = models.TextField(blank=True)
    
    detected_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        ordering = ['-detected_at']
    
    def __str__(self):
        return f"{self.get_conflict_type_display()} - {self.hearing1}"
