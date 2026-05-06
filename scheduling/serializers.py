from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    HearingType, JudgeAvailability, CourtRoomBooking, Hearing,
    HearingAttendee, HearingDocument, CalendarEvent, SchedulingConflict
)

User = get_user_model()

class HearingTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = HearingType
        fields = '__all__'

class JudgeAvailabilitySerializer(serializers.ModelSerializer):
    judge_name = serializers.CharField(source='judge.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = JudgeAvailability
        fields = [
            'id', 'judge', 'judge_name', 'date', 'start_time', 'end_time',
            'status', 'notes', 'is_recurring', 'recurrence_pattern',
            'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class CourtRoomBookingSerializer(serializers.ModelSerializer):
    courtroom_name = serializers.CharField(source='courtroom.room_number', read_only=True)
    booked_by_name = serializers.CharField(source='booked_by.get_full_name', read_only=True)
    
    class Meta:
        model = CourtRoomBooking
        fields = [
            'id', 'courtroom', 'courtroom_name', 'date', 'start_time', 'end_time',
            'status', 'purpose', 'booked_by', 'booked_by_name', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['booked_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['booked_by'] = self.context['request'].user
        return super().create(validated_data)

class HearingAttendeeSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    
    class Meta:
        model = HearingAttendee
        fields = [
            'id', 'attendee_type', 'name', 'email', 'phone_number', 'user', 'user_name',
            'attendance_status', 'arrival_time', 'departure_time', 'notes',
            'notification_sent', 'reminder_sent', 'created_at', 'updated_at'
        ]

class HearingDocumentSerializer(serializers.ModelSerializer):
    document_title = serializers.CharField(source='document.title', read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.get_full_name', read_only=True)
    
    class Meta:
        model = HearingDocument
        fields = [
            'id', 'document', 'document_title', 'is_required', 'submitted_at',
            'submitted_by', 'submitted_by_name', 'notes', 'created_at'
        ]

class HearingSerializer(serializers.ModelSerializer):
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    case_title = serializers.CharField(source='case.title', read_only=True)
    hearing_type_name = serializers.CharField(source='hearing_type.name', read_only=True)
    judge_name = serializers.CharField(source='judge.get_full_name', read_only=True)
    courtroom_name = serializers.CharField(source='courtroom.room_number', read_only=True)
    clerk_name = serializers.CharField(source='clerk.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    attendees = HearingAttendeeSerializer(many=True, read_only=True)
    hearing_documents = HearingDocumentSerializer(many=True, read_only=True)
    
    class Meta:
        model = Hearing
        fields = [
            'id', 'hearing_id', 'case', 'case_number', 'case_title',
            'hearing_type', 'hearing_type_name', 'scheduled_date',
            'scheduled_start_time', 'scheduled_end_time', 'actual_start_time',
            'actual_end_time', 'judge', 'judge_name', 'courtroom', 'courtroom_name',
            'clerk', 'clerk_name', 'status', 'priority', 'agenda',
            'special_requirements', 'is_public', 'requires_interpreter',
            'interpreter_language', 'notifications_sent', 'reminder_sent',
            'created_by', 'created_by_name', 'created_at', 'updated_at',
            'adjournment_reason', 'next_hearing_date', 'attendees', 'hearing_documents'
        ]
        read_only_fields = ['hearing_id', 'created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class CalendarEventSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    hearing_details = HearingSerializer(source='hearing', read_only=True)
    
    class Meta:
        model = CalendarEvent
        fields = [
            'id', 'title', 'description', 'event_type', 'start_datetime',
            'end_datetime', 'is_all_day', 'hearing', 'hearing_details',
            'user', 'user_name', 'is_recurring', 'recurrence_rule',
            'reminder_minutes', 'reminder_sent', 'created_by', 'created_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class SchedulingConflictSerializer(serializers.ModelSerializer):
    hearing1_details = serializers.CharField(source='hearing1.hearing_id', read_only=True)
    hearing2_details = serializers.CharField(source='hearing2.hearing_id', read_only=True)
    resolved_by_name = serializers.CharField(source='resolved_by.get_full_name', read_only=True)
    
    class Meta:
        model = SchedulingConflict
        fields = [
            'id', 'conflict_type', 'status', 'hearing1', 'hearing1_details',
            'hearing2', 'hearing2_details', 'description', 'resolution_notes',
            'detected_at', 'resolved_at', 'resolved_by', 'resolved_by_name'
        ]
        read_only_fields = ['detected_at']

class HearingCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating hearings"""
    class Meta:
        model = Hearing
        fields = [
            'case', 'hearing_type', 'scheduled_date', 'scheduled_start_time',
            'scheduled_end_time', 'judge', 'courtroom', 'clerk', 'priority',
            'agenda', 'special_requirements', 'is_public', 'requires_interpreter',
            'interpreter_language'
        ]
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)
