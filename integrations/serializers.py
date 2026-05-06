from rest_framework import serializers
from django.contrib.auth import get_user_model

from .models import IntegrationProvider, PaymentTransaction, IntegrationRequest

User = get_user_model()


class IntegrationProviderSerializer(serializers.ModelSerializer):
    """Serializer for IntegrationProvider model"""
    
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    provider_type_display = serializers.CharField(source='get_provider_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = IntegrationProvider
        fields = [
            'id', 'name', 'provider_type', 'provider_type_display', 'description',
            'base_url', 'api_version', 'api_key', 'api_secret', 'webhook_url',
            'auth_type', 'auth_config', 'rate_limit_per_minute', 'rate_limit_per_hour',
            'rate_limit_per_day', 'status', 'status_display', 'is_test_mode',
            'is_production_ready', 'health_check_url', 'last_health_check',
            'health_status', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'created_by', 'created_by_name', 'created_at', 'updated_at',
            'last_health_check', 'health_status'
        ]
        extra_kwargs = {
            'api_key': {'write_only': True},
            'api_secret': {'write_only': True}
        }
    
    def create(self, validated_data):
        """Set the created_by field to the current user"""
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class PaymentTransactionSerializer(serializers.ModelSerializer):
    """Serializer for PaymentTransaction model"""
    
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    provider_name = serializers.CharField(source='provider.name', read_only=True)
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    
    class Meta:
        model = PaymentTransaction
        fields = [
            'id', 'transaction_id', 'external_transaction_id', 'payment_type',
            'payment_type_display', 'amount', 'currency', 'description',
            'payer_name', 'payer_email', 'payer_phone', 'payer_id_number',
            'provider', 'provider_name', 'provider_response', 'status',
            'status_display', 'processed_at', 'failure_reason', 'case',
            'case_number', 'efiling', 'created_by', 'created_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'transaction_id', 'external_transaction_id', 'provider_response',
            'processed_at', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
    
    def create(self, validated_data):
        """Set the created_by field to the current user"""
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class IntegrationRequestSerializer(serializers.ModelSerializer):
    """Serializer for IntegrationRequest model"""
    
    provider_name = serializers.CharField(source='provider.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    
    class Meta:
        model = IntegrationRequest
        fields = [
            'id', 'request_id', 'provider', 'provider_name', 'method', 'url',
            'headers', 'request_data', 'request_timestamp', 'response_status_code',
            'response_data', 'response_headers', 'response_timestamp', 'status',
            'status_display', 'processing_time_ms', 'error_message', 'retry_count',
            'user', 'user_name', 'related_object_type', 'related_object_id',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'request_id', 'request_timestamp', 'response_status_code',
            'response_data', 'response_headers', 'response_timestamp', 'status',
            'processing_time_ms', 'error_message', 'retry_count', 'created_at', 'updated_at'
        ]


class PaymentCreateSerializer(serializers.Serializer):
    """Serializer for creating payment transactions"""
    
    provider_name = serializers.CharField(required=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=True)
    currency = serializers.CharField(max_length=3, default='ZMW')
    description = serializers.CharField(required=True)
    payer_name = serializers.CharField(max_length=200, required=True)
    payer_email = serializers.EmailField(required=True)
    payer_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    payer_id_number = serializers.CharField(max_length=50, required=False, allow_blank=True)
    payment_type = serializers.ChoiceField(
        choices=PaymentTransaction.PAYMENT_TYPES,
        default='filing_fee'
    )
    case_id = serializers.IntegerField(required=False, allow_null=True)
    efiling_id = serializers.IntegerField(required=False, allow_null=True)
    
    def validate_amount(self, value):
        """Validate amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero")
        return value
    
    def validate_currency(self, value):
        """Validate currency code"""
        if len(value) != 3:
            raise serializers.ValidationError("Currency must be a 3-letter code")
        return value.upper()


class DocumentUploadSerializer(serializers.Serializer):
    """Serializer for document upload requests"""
    
    provider_name = serializers.CharField(required=True)
    document_id = serializers.IntegerField(required=True)
    
    def validate_document_id(self, value):
        """Validate document exists"""
        try:
            from documents.models import Document
            Document.objects.get(id=value)
        except Document.DoesNotExist:
            raise serializers.ValidationError("Document not found")
        return value


class CommunicationSerializer(serializers.Serializer):
    """Serializer for communication requests"""
    
    provider_name = serializers.CharField(required=True)
    type = serializers.ChoiceField(choices=[('email', 'Email'), ('sms', 'SMS')], required=True)
    
    # Email fields
    to_email = serializers.EmailField(required=False)
    subject = serializers.CharField(required=False)
    message = serializers.CharField(required=True)
    html_content = serializers.CharField(required=False, allow_blank=True)
    from_email = serializers.EmailField(required=False)
    
    # SMS fields
    to_phone = serializers.CharField(required=False)
    
    def validate(self, data):
        """Validate required fields based on communication type"""
        if data['type'] == 'email':
            if not data.get('to_email'):
                raise serializers.ValidationError("to_email is required for email communication")
            if not data.get('subject'):
                raise serializers.ValidationError("subject is required for email communication")
        elif data['type'] == 'sms':
            if not data.get('to_phone'):
                raise serializers.ValidationError("to_phone is required for SMS communication")
        
        return data


class GovernmentAPISerializer(serializers.Serializer):
    """Serializer for government API requests"""
    
    provider_name = serializers.CharField(required=True)
    type = serializers.ChoiceField(
        choices=[
            ('verify_identity', 'Verify Identity'),
            ('criminal_record', 'Criminal Record'),
            ('business_verification', 'Business Verification')
        ],
        required=True
    )
    
    # Identity verification fields
    id_number = serializers.CharField(required=False)
    full_name = serializers.CharField(required=False)
    date_of_birth = serializers.DateField(required=False)
    
    # Business verification fields
    business_number = serializers.CharField(required=False)
    
    def validate(self, data):
        """Validate required fields based on request type"""
        if data['type'] == 'verify_identity':
            if not data.get('id_number'):
                raise serializers.ValidationError("id_number is required for identity verification")
            if not data.get('full_name'):
                raise serializers.ValidationError("full_name is required for identity verification")
        elif data['type'] == 'criminal_record':
            if not data.get('id_number'):
                raise serializers.ValidationError("id_number is required for criminal record search")
        elif data['type'] == 'business_verification':
            if not data.get('business_number'):
                raise serializers.ValidationError("business_number is required for business verification")
        
        return data


class IntegrationHealthCheckSerializer(serializers.Serializer):
    """Serializer for integration health check responses"""
    
    success = serializers.BooleanField()
    providers = serializers.DictField()
    timestamp = serializers.DateTimeField()


class ProviderHealthSerializer(serializers.Serializer):
    """Serializer for individual provider health status"""
    
    status = serializers.CharField()
    response_time = serializers.IntegerField(required=False)
    error = serializers.CharField(required=False, allow_blank=True)
