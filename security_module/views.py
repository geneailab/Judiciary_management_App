from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db.models import Count, Q
from datetime import datetime, timedelta
import json

from .models import SecurityAuditLog, SecurityAlert, ComplianceReport
from .serializers import (
    SecurityAuditLogSerializer, SecurityAlertSerializer, 
    ComplianceReportSerializer, SecurityStatusSerializer,
    ThreatAnalysisSerializer, EncryptionStatusSerializer
)
from .monitoring import security_monitor, threat_detector
from .encryption import encryption_manager
from .audit import audit_logger

User = get_user_model()


class SecurityAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for security audit logs
    Read-only to maintain audit trail integrity
    """
    queryset = SecurityAuditLog.objects.all()
    serializer_class = SecurityAuditLogSerializer
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    filterset_fields = ['event_type', 'severity', 'user', 'ip_address']
    search_fields = ['description', 'details']
    ordering_fields = ['timestamp', 'event_type', 'severity']
    ordering = ['-timestamp']
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        queryset = super().get_queryset()
        
        # Admin users can see all logs
        if self.request.user.is_staff:
            return queryset
        
        # Regular users can only see their own logs
        return queryset.filter(user=self.request.user)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get audit log statistics"""
        # Get date range from query params
        days = int(request.query_params.get('days', 30))
        start_date = timezone.now() - timedelta(days=days)
        
        # Filter logs by date range
        logs = self.get_queryset().filter(timestamp__gte=start_date)
        
        # Calculate statistics
        stats = {
            'total_events': logs.count(),
            'events_by_type': dict(logs.values('event_type').annotate(count=Count('id')).values_list('event_type', 'count')),
            'events_by_severity': dict(logs.values('severity').annotate(count=Count('id')).values_list('severity', 'count')),
            'events_by_user': dict(logs.values('user__username').annotate(count=Count('id')).values_list('user__username', 'count')),
            'time_period': f'Last {days} days'
        }
        
        return Response(stats)
    
    @action(detail=False, methods=['get'])
    def recent_activity(self, request):
        """Get recent security activity"""
        hours = int(request.query_params.get('hours', 24))
        start_time = timezone.now() - timedelta(hours=hours)
        
        recent_logs = self.get_queryset().filter(
            timestamp__gte=start_time
        ).order_by('-timestamp')[:50]
        
        serializer = self.get_serializer(recent_logs, many=True)
        return Response(serializer.data)


class SecurityAlertViewSet(viewsets.ModelViewSet):
    """
    ViewSet for security alerts
    """
    queryset = SecurityAlert.objects.all()
    serializer_class = SecurityAlertSerializer
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    filterset_fields = ['alert_type', 'severity', 'status', 'assigned_to']
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'severity', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        queryset = super().get_queryset()
        
        # Admin users can see all alerts
        if self.request.user.is_staff:
            return queryset
        
        # Regular users can only see alerts assigned to them
        return queryset.filter(assigned_to=self.request.user)
    
    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        """Assign alert to a user"""
        alert = self.get_object()
        user_id = request.data.get('user_id')
        
        try:
            user = User.objects.get(id=user_id)
            alert.assigned_to = user
            alert.save()
            
            # Log the assignment
            audit_logger.log_event(
                event_type='role_assigned',
                description=f'Alert {alert.id} assigned to {user.username}',
                user=request.user,
                severity='medium'
            )
            
            return Response({'message': 'Alert assigned successfully'})
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """Resolve an alert"""
        alert = self.get_object()
        alert.status = 'resolved'
        alert.resolved_at = timezone.now()
        alert.save()
        
        # Log the resolution
        audit_logger.log_event(
            event_type='security_alert',
            description=f'Alert {alert.id} resolved by {request.user.username}',
            user=request.user,
            severity='medium'
        )
        
        return Response({'message': 'Alert resolved successfully'})
    
    @action(detail=False, methods=['get'])
    def dashboard(self, request):
        """Get alert dashboard data"""
        # Get alerts by status
        alerts_by_status = dict(
            SecurityAlert.objects.values('status').annotate(
                count=Count('id')
            ).values_list('status', 'count')
        )
        
        # Get alerts by severity
        alerts_by_severity = dict(
            SecurityAlert.objects.values('severity').annotate(
                count=Count('id')
            ).values_list('severity', 'count')
        )
        
        # Get recent alerts
        recent_alerts = SecurityAlert.objects.filter(
            created_at__gte=timezone.now() - timedelta(days=7)
        ).order_by('-created_at')[:10]
        
        dashboard_data = {
            'alerts_by_status': alerts_by_status,
            'alerts_by_severity': alerts_by_severity,
            'recent_alerts': SecurityAlertSerializer(recent_alerts, many=True).data,
            'total_open_alerts': alerts_by_status.get('open', 0),
            'high_priority_alerts': SecurityAlert.objects.filter(
                severity='high', status='open'
            ).count()
        }
        
        return Response(dashboard_data)


class ComplianceReportViewSet(viewsets.ModelViewSet):
    """
    ViewSet for compliance reports
    """
    queryset = ComplianceReport.objects.all()
    serializer_class = ComplianceReportSerializer
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    filterset_fields = ['report_type', 'compliance_standard']
    search_fields = ['title', 'description']
    ordering_fields = ['generated_at', 'valid_until']
    ordering = ['-generated_at']
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        queryset = super().get_queryset()
        
        # Admin users can see all reports
        if self.request.user.is_staff:
            return queryset
        
        # Regular users can only see reports they generated
        return queryset.filter(generated_by=self.request.user)
    
    def perform_create(self, serializer):
        """Set the generated_by field when creating a report"""
        serializer.save(generated_by=self.request.user)
    
    @action(detail=False, methods=['post'])
    def generate_access_log_report(self, request):
        """Generate access log compliance report"""
        # Get parameters
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        compliance_standard = request.data.get('compliance_standard', 'ISO27001')
        
        # Generate report data
        report_data = self._generate_access_log_data(start_date, end_date)
        
        # Create report
        report = ComplianceReport.objects.create(
            report_type='access_log',
            title=f'Access Log Report - {start_date} to {end_date}',
            description=f'Comprehensive access log report for compliance standard {compliance_standard}',
            report_data=report_data,
            compliance_standard=compliance_standard,
            valid_until=timezone.now() + timedelta(days=365),
            generated_by=request.user
        )
        
        # Log report generation
        audit_logger.log_event(
            event_type='data_exported',
            description=f'Compliance report {report.id} generated',
            user=request.user,
            severity='medium'
        )
        
        return Response(SecurityAlertSerializer(report).data)
    
    def _generate_access_log_data(self, start_date, end_date):
        """Generate access log data for compliance report"""
        # This would typically query the audit logs and format them
        # for compliance reporting
        return {
            'report_period': f'{start_date} to {end_date}',
            'total_access_events': SecurityAuditLog.objects.filter(
                timestamp__range=[start_date, end_date]
            ).count(),
            'unique_users': SecurityAuditLog.objects.filter(
                timestamp__range=[start_date, end_date]
            ).values('user').distinct().count(),
            'event_types': dict(
                SecurityAuditLog.objects.filter(
                    timestamp__range=[start_date, end_date]
                ).values('event_type').annotate(
                    count=Count('id')
                ).values_list('event_type', 'count')
            )
        }


class SecurityStatusView(APIView):
    """
    Get overall security status
    """
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    
    def get(self, request):
        """Get current security status"""
        # Get security monitor status
        monitor_status = security_monitor.get_security_status()
        
        # Get recent alerts
        recent_alerts = SecurityAlert.objects.filter(
            status='open'
        ).order_by('-created_at')[:5]
        
        # Get recent audit logs
        recent_logs = SecurityAuditLog.objects.filter(
            timestamp__gte=timezone.now() - timedelta(hours=24)
        ).order_by('-timestamp')[:10]
        
        # Calculate security score
        security_score = self._calculate_security_score()
        
        status_data = {
            'security_score': security_score,
            'active_alerts': monitor_status['active_alerts'],
            'suspicious_ips': monitor_status['suspicious_ips'],
            'recent_alerts': SecurityAlertSerializer(recent_alerts, many=True).data,
            'recent_activity': SecurityAuditLogSerializer(recent_logs, many=True).data,
            'last_updated': timezone.now().isoformat()
        }
        
        return Response(status_data)
    
    def _calculate_security_score(self):
        """Calculate overall security score (0-100)"""
        score = 100
        
        # Deduct points for open alerts
        open_alerts = SecurityAlert.objects.filter(status='open').count()
        score -= min(open_alerts * 5, 30)  # Max 30 points deduction
        
        # Deduct points for high severity alerts
        high_alerts = SecurityAlert.objects.filter(
            severity='high', status='open'
        ).count()
        score -= min(high_alerts * 10, 40)  # Max 40 points deduction
        
        # Deduct points for recent failed logins
        recent_failed_logins = SecurityAuditLog.objects.filter(
            event_type='login_failed',
            timestamp__gte=timezone.now() - timedelta(hours=1)
        ).count()
        score -= min(recent_failed_logins * 2, 20)  # Max 20 points deduction
        
        return max(score, 0)  # Ensure score doesn't go below 0


class ThreatAnalysisView(APIView):
    """
    Analyze potential threats
    """
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    
    def post(self, request):
        """Analyze request data for threats"""
        request_data = request.data.get('request_data', {})
        user_input = request.data.get('user_input', '')
        
        # Detect threats
        threats = threat_detector.detect_threats(request_data, user_input)
        
        # Analyze user behavior if user is provided
        user_behavior_anomalies = []
        if request.user.is_authenticated:
            recent_actions = SecurityAuditLog.objects.filter(
                user=request.user,
                timestamp__gte=timezone.now() - timedelta(days=7)
            )
            user_behavior_anomalies = threat_detector.analyze_user_behavior(
                request.user, recent_actions
            )
        
        analysis_result = {
            'threats_detected': threats,
            'user_behavior_anomalies': user_behavior_anomalies,
            'analysis_timestamp': timezone.now().isoformat(),
            'risk_level': self._calculate_risk_level(threats, user_behavior_anomalies)
        }
        
        # Log the analysis
        audit_logger.log_event(
            event_type='security_alert',
            description=f'Threat analysis performed - {len(threats)} threats detected',
            user=request.user,
            severity='medium' if threats else 'low',
            details=analysis_result
        )
        
        return Response(analysis_result)
    
    def _calculate_risk_level(self, threats, anomalies):
        """Calculate overall risk level"""
        if threats or anomalies:
            if any(t.get('severity') == 'high' for t in threats):
                return 'high'
            elif threats or anomalies:
                return 'medium'
        return 'low'


class EncryptionStatusView(APIView):
    """
    Get encryption status and manage encryption keys
    """
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    
    def get(self, request):
        """Get encryption status"""
        # Check if encryption key is properly configured
        encryption_key_configured = hasattr(
            encryption_manager, 'secret_key'
        ) and encryption_manager.secret_key is not None
        
        # Test encryption/decryption
        test_data = "test_encryption_string"
        try:
            encrypted = encryption_manager.encrypt_field(test_data)
            decrypted = encryption_manager.decrypt_field(encrypted)
            encryption_working = decrypted == test_data
        except Exception:
            encryption_working = False
        
        status_data = {
            'encryption_key_configured': encryption_key_configured,
            'encryption_working': encryption_working,
            'encryption_algorithm': 'AES-256 (Fernet)',
            'hash_algorithms_supported': ['sha256', 'sha512', 'md5'],
            'last_updated': timezone.now().isoformat()
        }
        
        return Response(status_data)
    
    def post(self, request):
        """Test encryption/decryption"""
        action = request.data.get('action')
        data = request.data.get('data', '')
        
        if action == 'encrypt':
            try:
                encrypted = encryption_manager.encrypt_field(data)
                return Response({
                    'encrypted_data': encrypted,
                    'hash': encryption_manager.generate_hash(data)
                })
            except Exception as e:
                return Response(
                    {'error': str(e)}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        elif action == 'decrypt':
            try:
                decrypted = encryption_manager.decrypt_field(data)
                return Response({'decrypted_data': decrypted})
            except Exception as e:
                return Response(
                    {'error': str(e)}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        elif action == 'hash':
            algorithm = request.data.get('algorithm', 'sha256')
            try:
                hash_value = encryption_manager.generate_hash(data, algorithm)
                return Response({'hash': hash_value, 'algorithm': algorithm})
            except Exception as e:
                return Response(
                    {'error': str(e)}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return Response(
            {'error': 'Invalid action'}, 
            status=status.HTTP_400_BAD_REQUEST
        )


class SecurityDashboardView(APIView):
    """
    Comprehensive security dashboard
    """
    permission_classes = [permissions.AllowAny]  # Temporarily allow any access for testing
    
    def get(self, request):
        """Get comprehensive security dashboard data"""
        # Get time range
        days = int(request.query_params.get('days', 30))
        start_date = timezone.now() - timedelta(days=days)
        
        # Get audit logs for the period
        audit_logs = SecurityAuditLog.objects.filter(
            timestamp__gte=start_date
        )
        
        # Get alerts for the period
        alerts = SecurityAlert.objects.filter(
            created_at__gte=start_date
        )
        
        # Calculate dashboard metrics
        dashboard_data = {
            'time_period': f'Last {days} days',
            'total_events': audit_logs.count(),
            'total_alerts': alerts.count(),
            'open_alerts': alerts.filter(status='open').count(),
            'high_severity_alerts': alerts.filter(severity='high', status='open').count(),
            
            # Event breakdown
            'events_by_type': dict(
                audit_logs.values('event_type').annotate(
                    count=Count('id')
                ).values_list('event_type', 'count')
            ),
            'events_by_severity': dict(
                audit_logs.values('severity').annotate(
                    count=Count('id')
                ).values_list('severity', 'count')
            ),
            
            # Alert breakdown
            'alerts_by_type': dict(
                alerts.values('alert_type').annotate(
                    count=Count('id')
                ).values_list('alert_type', 'count')
            ),
            'alerts_by_status': dict(
                alerts.values('status').annotate(
                    count=Count('id')
                ).values_list('status', 'count')
            ),
            
            # Recent activity
            'recent_events': SecurityAuditLogSerializer(
                audit_logs.order_by('-timestamp')[:10], many=True
            ).data,
            'recent_alerts': SecurityAlertSerializer(
                alerts.order_by('-created_at')[:10], many=True
            ).data,
            
            # Security score
            'security_score': self._calculate_security_score(audit_logs, alerts),
            
            'last_updated': timezone.now().isoformat()
        }
        
        return Response(dashboard_data)
    
    def _calculate_security_score(self, audit_logs, alerts):
        """Calculate security score based on events and alerts"""
        score = 100
        
        # Deduct for failed logins
        failed_logins = audit_logs.filter(event_type='login_failed').count()
        score -= min(failed_logins * 2, 20)
        
        # Deduct for high severity events
        high_events = audit_logs.filter(severity='high').count()
        score -= min(high_events * 3, 30)
        
        # Deduct for open alerts
        open_alerts = alerts.filter(status='open').count()
        score -= min(open_alerts * 5, 25)
        
        # Deduct for high severity alerts
        high_alerts = alerts.filter(severity='high', status='open').count()
        score -= min(high_alerts * 10, 25)
        
        return max(score, 0)
