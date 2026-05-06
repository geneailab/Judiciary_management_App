from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import SecurityAuditLog, SecurityAlert, ComplianceReport

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class SecurityAuditLogSerializer(serializers.ModelSerializer):
    """Serializer for SecurityAuditLog model"""
    user = UserSerializer(read_only=True)
    event_type_display = serializers.CharField(source='get_event_type_display', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    
    class Meta:
        model = SecurityAuditLog
        fields = [
            'id', 'timestamp', 'event_type', 'event_type_display', 'severity', 
            'severity_display', 'user', 'session_id', 'ip_address', 'user_agent',
            'request_method', 'request_path', 'request_data', 'description',
            'details', 'metadata', 'compliance_standard', 'processed'
        ]
        read_only_fields = [
            'id', 'timestamp', 'event_type', 'severity', 'user', 'session_id',
            'ip_address', 'user_agent', 'request_method', 'request_path',
            'request_data', 'description', 'details', 'metadata',
            'compliance_standard', 'processed'
        ]


class SecurityAlertSerializer(serializers.ModelSerializer):
    """Serializer for SecurityAlert model"""
    assigned_to = UserSerializer(read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = SecurityAlert
        fields = [
            'id', 'alert_type', 'alert_type_display', 'severity', 'severity_display',
            'status', 'status_display', 'title', 'description', 'details',
            'assigned_to', 'created_at', 'updated_at', 'resolved_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ComplianceReportSerializer(serializers.ModelSerializer):
    """Serializer for ComplianceReport model"""
    generated_by = UserSerializer(read_only=True)
    report_type_display = serializers.CharField(source='get_report_type_display', read_only=True)
    
    class Meta:
        model = ComplianceReport
        fields = [
            'id', 'report_type', 'report_type_display', 'title', 'description',
            'report_data', 'generated_at', 'valid_until', 'compliance_standard',
            'generated_by'
        ]
        read_only_fields = ['id', 'generated_at']


class SecurityStatusSerializer(serializers.Serializer):
    """Serializer for security status data"""
    security_score = serializers.IntegerField()
    active_alerts = serializers.IntegerField()
    suspicious_ips = serializers.IntegerField()
    recent_alerts = SecurityAlertSerializer(many=True)
    recent_activity = SecurityAuditLogSerializer(many=True)
    last_updated = serializers.DateTimeField()


class ThreatAnalysisSerializer(serializers.Serializer):
    """Serializer for threat analysis results"""
    threats_detected = serializers.ListField()
    user_behavior_anomalies = serializers.ListField()
    analysis_timestamp = serializers.DateTimeField()
    risk_level = serializers.CharField()


class EncryptionStatusSerializer(serializers.Serializer):
    """Serializer for encryption status"""
    encryption_key_configured = serializers.BooleanField()
    encryption_working = serializers.BooleanField()
    encryption_algorithm = serializers.CharField()
    hash_algorithms_supported = serializers.ListField()
    last_updated = serializers.DateTimeField()


class SecurityDashboardSerializer(serializers.Serializer):
    """Serializer for security dashboard data"""
    time_period = serializers.CharField()
    total_events = serializers.IntegerField()
    total_alerts = serializers.IntegerField()
    open_alerts = serializers.IntegerField()
    high_severity_alerts = serializers.IntegerField()
    events_by_type = serializers.DictField()
    events_by_severity = serializers.DictField()
    alerts_by_type = serializers.DictField()
    alerts_by_status = serializers.DictField()
    recent_events = SecurityAuditLogSerializer(many=True)
    recent_alerts = SecurityAlertSerializer(many=True)
    security_score = serializers.IntegerField()
    last_updated = serializers.DateTimeField()


class AlertAssignmentSerializer(serializers.Serializer):
    """Serializer for alert assignment"""
    user_id = serializers.IntegerField()


class ComplianceReportGenerationSerializer(serializers.Serializer):
    """Serializer for compliance report generation"""
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    compliance_standard = serializers.CharField(default='ISO27001')


class ThreatAnalysisRequestSerializer(serializers.Serializer):
    """Serializer for threat analysis requests"""
    request_data = serializers.DictField(required=False)
    user_input = serializers.CharField(required=False)


class EncryptionTestSerializer(serializers.Serializer):
    """Serializer for encryption testing"""
    action = serializers.ChoiceField(choices=['encrypt', 'decrypt', 'hash'])
    data = serializers.CharField()
    algorithm = serializers.ChoiceField(
        choices=['sha256', 'sha512', 'md5'], 
        required=False
    )

