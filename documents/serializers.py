from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    DocumentType, Document, DocumentVersion, DocumentAccess, 
    DocumentShare, DigitalSignature
)

User = get_user_model()

class DocumentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentType
        fields = '__all__'

class DocumentVersionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = DocumentVersion
        fields = [
            'id', 'version_number', 'file', 'file_size', 'file_hash',
            'changes_description', 'created_by', 'created_by_name', 'created_at'
        ]
        read_only_fields = ['file_size', 'file_hash']

class DigitalSignatureSerializer(serializers.ModelSerializer):
    signer_name = serializers.CharField(source='signer.get_full_name', read_only=True)
    
    class Meta:
        model = DigitalSignature
        fields = [
            'id', 'signer', 'signer_name', 'signature_type', 'signature_data',
            'certificate_info', 'is_verified', 'verification_method',
            'signed_at', 'verified_at', 'ip_address', 'device_info', 'location'
        ]
        read_only_fields = ['signed_at', 'verified_at', 'ip_address']

class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.get_full_name', read_only=True)
    signed_by_name = serializers.CharField(source='signed_by.get_full_name', read_only=True)
    document_type_name = serializers.CharField(source='document_type.name', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    case_title = serializers.CharField(source='case.title', read_only=True)
    versions = DocumentVersionSerializer(many=True, read_only=True)
    signatures = DigitalSignatureSerializer(many=True, read_only=True)
    
    class Meta:
        model = Document
        fields = [
            'id', 'title', 'document_type', 'document_type_name', 'case', 
            'case_number', 'case_title', 'file', 'file_size', 'file_hash',
            'status', 'confidentiality_level', 'description', 'tags', 'metadata',
            'uploaded_by', 'uploaded_by_name', 'reviewed_by', 'reviewed_by_name',
            'created_at', 'updated_at', 'reviewed_at', 'is_signed', 'signature_data',
            'signed_by', 'signed_by_name', 'signed_at', 'versions', 'signatures'
        ]
        read_only_fields = [
            'file_size', 'file_hash', 'uploaded_by', 'created_at', 'updated_at'
        ]
    
    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        return super().create(validated_data)

class DocumentAccessSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    document_title = serializers.CharField(source='document.title', read_only=True)
    
    class Meta:
        model = DocumentAccess
        fields = [
            'id', 'document', 'document_title', 'user', 'user_name',
            'access_type', 'ip_address', 'user_agent', 'accessed_at'
        ]

class DocumentShareSerializer(serializers.ModelSerializer):
    shared_by_name = serializers.CharField(source='shared_by.get_full_name', read_only=True)
    shared_with_name = serializers.CharField(source='shared_with.get_full_name', read_only=True)
    document_title = serializers.CharField(source='document.title', read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = DocumentShare
        fields = [
            'id', 'document', 'document_title', 'shared_by', 'shared_by_name',
            'shared_with', 'shared_with_name', 'can_view', 'can_download',
            'can_edit', 'expires_at', 'is_active', 'created_at', 'last_accessed',
            'is_expired'
        ]
        read_only_fields = ['shared_by', 'created_at', 'last_accessed']
    
    def create(self, validated_data):
        validated_data['shared_by'] = self.context['request'].user
        return super().create(validated_data)

class DocumentUploadSerializer(serializers.ModelSerializer):
    """Simplified serializer for document uploads"""
    class Meta:
        model = Document
        fields = [
            'title', 'document_type', 'case', 'file', 'description',
            'tags', 'confidentiality_level', 'metadata'
        ]
    
    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        return super().create(validated_data)
