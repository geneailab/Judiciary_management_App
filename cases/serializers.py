from rest_framework import serializers
from .models import CaseType, Case, CaseParty, CaseStatus, CaseNote
from accounts.serializers import UserSerializer
from courts.serializers import CourtSerializer

class CaseTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CaseType
        fields = '__all__'

class CasePartySerializer(serializers.ModelSerializer):
    lawyer = UserSerializer(read_only=True)
    lawyer_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = CaseParty
        fields = '__all__'

class CaseStatusSerializer(serializers.ModelSerializer):
    changed_by = UserSerializer(read_only=True)

    class Meta:
        model = CaseStatus
        fields = '__all__'

class CaseNoteSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)

    class Meta:
        model = CaseNote
        fields = '__all__'

class CaseSerializer(serializers.ModelSerializer):
    case_type = CaseTypeSerializer(read_only=True)
    court = CourtSerializer(read_only=True)
    assigned_judge = UserSerializer(read_only=True)
    created_by = UserSerializer(read_only=True)
    parties = CasePartySerializer(many=True, read_only=True)
    status_history = CaseStatusSerializer(many=True, read_only=True)
    notes = CaseNoteSerializer(many=True, read_only=True)
    
    # Write-only fields for IDs
    case_type_id = serializers.IntegerField(write_only=True)
    court_id = serializers.IntegerField(write_only=True)
    assigned_judge_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = Case
        fields = '__all__'
        read_only_fields = ('case_number', 'created_by', 'created_at', 'updated_at')

    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class CaseListSerializer(serializers.ModelSerializer):
    """Simplified serializer for case lists"""
    case_type = serializers.StringRelatedField()
    court = serializers.StringRelatedField()
    assigned_judge = serializers.StringRelatedField()
    next_hearing_date = serializers.SerializerMethodField()

    class Meta:
        model = Case
        fields = ('id', 'case_number', 'title', 'case_type', 'court', 
                 'status', 'priority', 'assigned_judge', 'filing_date', 
                 'next_hearing_date')
    
    def get_next_hearing_date(self, obj):
        """Get the next scheduled hearing date for this case"""
        from django.utils import timezone
        next_hearing = obj.hearings.filter(
            scheduled_date__gte=timezone.now().date(),
            status='scheduled'
        ).order_by('scheduled_date').first()
        
        if next_hearing:
            return next_hearing.scheduled_date
        return None
