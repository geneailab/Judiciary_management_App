from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    FilingType, EFiling, EFilingDocument, EFilingWorkflow,
    EFilingPayment, EFilingNotification, EFilingAudit
)

User = get_user_model()

class FilingTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FilingType
        fields = '__all__'

class EFilingDocumentSerializer(serializers.ModelSerializer):
    document_title = serializers.CharField(source='document.title', read_only=True)
    document_file = serializers.FileField(source='document.file', read_only=True)
    validated_by_name = serializers.CharField(source='validated_by.get_full_name', read_only=True)
    
    class Meta:
        model = EFilingDocument
        fields = [
            'id', 'document', 'document_title', 'document_file', 'document_type',
            'is_required', 'status', 'validation_errors', 'validated_by',
            'validated_by_name', 'validated_at', 'order', 'notes',
            'created_at', 'updated_at'
        ]

class EFilingWorkflowSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True)
    
    class Meta:
        model = EFilingWorkflow
        fields = [
            'id', 'step_name', 'step_order', 'description', 'assigned_to',
            'assigned_to_name', 'status', 'started_at', 'completed_at',
            'due_date', 'result_data', 'notes', 'created_at', 'updated_at'
        ]

class EFilingPaymentSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = EFilingPayment
        fields = [
            'id', 'payment_reference', 'amount', 'payment_method', 'status',
            'transaction_id', 'gateway_response', 'initiated_at', 'completed_at',
            'receipt_number', 'receipt_generated', 'created_by', 'created_by_name'
        ]
        read_only_fields = ['payment_reference', 'created_by']

class EFilingNotificationSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source='recipient.get_full_name', read_only=True)
    
    class Meta:
        model = EFilingNotification
        fields = [
            'id', 'recipient', 'recipient_name', 'notification_type',
            'delivery_method', 'status', 'subject', 'message', 'template_data',
            'sent_at', 'delivered_at', 'read_at', 'error_message',
            'retry_count', 'max_retries', 'created_at'
        ]

class EFilingAuditSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    
    class Meta:
        model = EFilingAudit
        fields = [
            'id', 'user', 'user_name', 'action', 'description',
            'old_values', 'new_values', 'ip_address', 'user_agent', 'timestamp'
        ]

class EFilingSerializer(serializers.ModelSerializer):
    filing_type_name = serializers.CharField(source='filing_type.name', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    court_name = serializers.CharField(source='court.name', read_only=True)
    lawyer_name = serializers.CharField(source='lawyer.get_full_name', read_only=True)
    assigned_clerk_name = serializers.CharField(source='assigned_clerk.get_full_name', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    documents = EFilingDocumentSerializer(many=True, read_only=True)
    workflow_steps = EFilingWorkflowSerializer(many=True, read_only=True)
    payment = EFilingPaymentSerializer(read_only=True)
    notifications = EFilingNotificationSerializer(many=True, read_only=True)
    audit_logs = EFilingAuditSerializer(many=True, read_only=True)
    
    class Meta:
        model = EFiling
        fields = [
            'id', 'filing_id', 'filing_number', 'filing_type', 'filing_type_name',
            'case', 'case_number', 'court', 'court_name', 'title', 'description',
            'priority', 'filer_name', 'filer_email', 'filer_phone', 'filer_address',
            'is_self_represented', 'lawyer', 'lawyer_name', 'bar_number',
            'status', 'submission_date', 'expected_completion_date',
            'actual_completion_date', 'total_fee', 'fee_paid', 'payment_reference',
            'payment_date', 'assigned_clerk', 'assigned_clerk_name', 'reviewed_by',
            'reviewed_by_name', 'reviewed_at', 'validation_errors', 'rejection_reason',
            'metadata', 'created_by', 'created_by_name', 'created_at', 'updated_at',
            'documents', 'workflow_steps', 'payment', 'notifications', 'audit_logs'
        ]
        read_only_fields = [
            'filing_id', 'filing_number', 'submission_date', 'created_by',
            'created_at', 'updated_at'
        ]
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class EFilingCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating e-filings"""
    class Meta:
        model = EFiling
        fields = [
            'filing_type', 'case', 'court', 'title', 'description', 'priority',
            'filer_name', 'filer_email', 'filer_phone', 'filer_address',
            'is_self_represented', 'lawyer', 'bar_number', 'metadata'
        ]
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        efiling = super().create(validated_data)
        
        # Calculate fees
        efiling.calculate_total_fee()
        efiling.save()
        
        return efiling

class EFilingSubmissionSerializer(serializers.Serializer):
    """Serializer for submitting e-filings"""
    documents = serializers.ListField(
        child=serializers.FileField(),
        required=True,
        help_text="List of documents to upload"
    )
    document_types = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=True,
        help_text="Document types corresponding to uploaded files"
    )
    
    def validate(self, data):
        if len(data['documents']) != len(data['document_types']):
            raise serializers.ValidationError(
                "Number of documents must match number of document types"
            )
        return data
