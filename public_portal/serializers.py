from rest_framework import serializers
from django.utils import timezone
from datetime import datetime

from cases.models import Case, CaseType
from courts.models import Court
from scheduling.models import Hearing, HearingType
from .models import PublicNotice


class PublicCaseSearchSerializer(serializers.ModelSerializer):
    """Serializer for public case search results"""
    
    case_type_name = serializers.CharField(source='case_type.name', read_only=True)
    court_name = serializers.CharField(source='court.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_date = serializers.DateField(format='%Y-%m-%d')
    last_updated = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    
    class Meta:
        model = Case
        fields = [
            'id', 'case_number', 'title', 'case_type_name', 'court_name',
            'status', 'status_display', 'created_date', 'last_updated'
        ]


class PublicCaseDetailSerializer(serializers.ModelSerializer):
    """Serializer for public case detail view"""
    
    case_type_name = serializers.CharField(source='case_type.name', read_only=True)
    court_name = serializers.CharField(source='court.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_date = serializers.DateField(format='%Y-%m-%d')
    last_updated = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    
    # Related data
    total_hearings = serializers.SerializerMethodField()
    next_hearing = serializers.SerializerMethodField()
    documents_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Case
        fields = [
            'id', 'case_number', 'title', 'case_type_name', 'court_name',
            'status', 'status_display', 'description', 'created_date', 'last_updated',
            'total_hearings', 'next_hearing', 'documents_count'
        ]
    
    def get_total_hearings(self, obj):
        """Get total number of hearings for this case"""
        return obj.hearing_set.count()
    
    def get_next_hearing(self, obj):
        """Get next scheduled hearing"""
        next_hearing = obj.hearing_set.filter(
            scheduled_start_time__gte=timezone.now(),
            status='scheduled'
        ).order_by('scheduled_start_time').first()
        
        if next_hearing:
            return {
                'id': next_hearing.id,
                'scheduled_time': next_hearing.scheduled_start_time.strftime('%Y-%m-%d %H:%M'),
                'courtroom': next_hearing.courtroom.room_number if next_hearing.courtroom else None,
                'hearing_type': next_hearing.hearing_type.name if next_hearing.hearing_type else None
            }
            return None
        
    def get_documents_count(self, obj):
        """Get count of public documents"""
        # This would need to be implemented based on your document model
        return 0


class PublicHearingSerializer(serializers.ModelSerializer):
    """Serializer for public hearing information"""
    
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    case_title = serializers.CharField(source='case.title', read_only=True)
    hearing_type_name = serializers.CharField(source='hearing_type.name', read_only=True)
    courtroom_number = serializers.CharField(source='courtroom.room_number', read_only=True)
    court_name = serializers.CharField(source='court.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    scheduled_start_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    scheduled_end_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    
    class Meta:
        model = Hearing
        fields = [
            'id', 'case_number', 'case_title', 'hearing_type_name',
            'courtroom_number', 'court_name', 'status', 'status_display',
            'scheduled_start_time', 'scheduled_end_time', 'notes'
        ]


class PublicNoticeSerializer(serializers.ModelSerializer):
    """Serializer for public notices"""
    
    notice_type_display = serializers.CharField(source='get_notice_type_display', read_only=True)
    created_date = serializers.DateField(format='%Y-%m-%d')
    expiry_date = serializers.DateField(format='%Y-%m-%d')
    
    class Meta:
        model = PublicNotice
        fields = [
            'id', 'title', 'content', 'notice_type', 'notice_type_display',
            'created_date', 'expiry_date', 'is_active'
        ]


class CourtStatisticsSerializer(serializers.Serializer):
    """Serializer for court statistics"""
    
    total_cases = serializers.IntegerField()
    active_cases = serializers.IntegerField()
    completed_cases = serializers.IntegerField()
    pending_hearings = serializers.IntegerField()
    today_hearings = serializers.IntegerField()
    case_types_distribution = serializers.DictField()
    monthly_filings = serializers.ListField()
    average_case_duration = serializers.FloatField()
    last_updated = serializers.DateTimeField()


class SearchSuggestionSerializer(serializers.Serializer):
    """Serializer for search suggestions"""
    
    text = serializers.CharField()
    type = serializers.CharField()  # 'case', 'court', 'case_type'
    relevance_score = serializers.FloatField()


class PublicPortalHealthSerializer(serializers.Serializer):
    """Serializer for health check response"""
    
    status = serializers.CharField()
    services = serializers.DictField()
    timestamp = serializers.DateTimeField()
    error = serializers.CharField(required=False)
