from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Avg, Sum, Q, F
from django.utils import timezone
from datetime import timedelta, datetime
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.http import HttpResponse
import json
import csv
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from .models import (
    ReportTemplate, ReportInstance, DashboardWidget, 
    AnalyticsEvent, PerformanceMetric, ScheduledReport, ReportExport
)
from .serializers import (
    ReportTemplateSerializer, ReportInstanceSerializer, DashboardWidgetSerializer,
    AnalyticsEventSerializer, PerformanceMetricSerializer, DashboardSummarySerializer,
    CaseAnalyticsSerializer, JudgePerformanceSerializer, CourtEfficiencySerializer
)
from cases.models import Case
from courts.models import Court
from accounts.models import User
from scheduling.models import Hearing
from documents.models import Document
from accounts.permissions import IsJudgeOrClerk, IsAdminOrManager

User = get_user_model()

class ReportTemplateViewSet(viewsets.ModelViewSet):
    queryset = ReportTemplate.objects.all()
    serializer_class = ReportTemplateSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def generate(self, request, pk=None):
        """Generate a report from template"""
        template = self.get_object()
        parameters = request.data.get('parameters', {})
        
        # Create report instance
        report_instance = ReportInstance.objects.create(
            template=template,
            title=f"{template.name} - {timezone.now().strftime('%Y-%m-%d %H:%M')}",
            parameters=parameters,
            generated_by=request.user,
            status='processing'
        )
        
        try:
            # Generate report data based on template type
            data = self._generate_report_data(template, parameters)
            
            report_instance.data = data
            report_instance.status = 'completed'
            report_instance.save()
            
            return Response({
                'report_id': report_instance.id,
                'status': 'completed',
                'data': data
            })
        
        except Exception as e:
            report_instance.status = 'failed'
            report_instance.error_message = str(e)
            report_instance.save()
            
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _generate_report_data(self, template, parameters):
        """Generate report data based on template configuration"""
        if template.report_type == 'dashboard':
            return self._generate_dashboard_data(parameters)
        elif template.report_type == 'case_analytics':
            return self._generate_case_analytics(parameters)
        elif template.report_type == 'judge_performance':
            return self._generate_judge_performance(parameters)
        elif template.report_type == 'court_efficiency':
            return self._generate_court_efficiency(parameters)
        elif template.report_type == 'financial':
            return self._generate_financial_report(parameters)
        elif template.report_type == 'system_usage':
            return self._generate_system_usage(parameters)
        else:
            return {}

class DashboardViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DashboardWidget.objects.filter(is_active=True)
    serializer_class = DashboardWidgetSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter widgets based on user role"""
        user_role = self.request.user.user_type
        return self.queryset.filter(
            Q(access_roles__contains=[user_role]) | Q(access_roles=[])
        )
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get dashboard summary data"""
        cache_key = f"dashboard_summary_{request.user.user_type}"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        # Calculate summary metrics
        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)
        
        summary_data = {
            'total_cases': Case.objects.count(),
            'active_cases': Case.objects.filter(status__in=['filed', 'in_progress']).count(),
            'completed_cases': Case.objects.filter(status='closed').count(),
            'pending_hearings': Hearing.objects.filter(
                scheduled_date__gte=now,
                status='scheduled'
            ).count(),
            'total_documents': Document.objects.count(),
            'active_judges': User.objects.filter(user_type='judge', is_active_judge=True).count(),
            'court_utilization': self._calculate_court_utilization(),
            'avg_case_duration': self._calculate_avg_case_duration(),
            'recent_activities': self._get_recent_activities(),
            'performance_metrics': self._get_performance_summary()
        }
        
        # Cache for 5 minutes
        cache.set(cache_key, summary_data, 300)
        
        serializer = DashboardSummarySerializer(summary_data)
        return Response(serializer.data)
    
    def _calculate_court_utilization(self):
        """Calculate overall court utilization percentage"""
        total_courtrooms = Court.objects.aggregate(
            total=Sum('courtrooms__capacity')
        )['total'] or 0
        
        if total_courtrooms == 0:
            return 0.0
        
        # Calculate based on scheduled hearings
        scheduled_hearings = Hearing.objects.filter(
            scheduled_date__date=timezone.now().date(),
            status='scheduled'
        ).count()
        
        return round((scheduled_hearings / total_courtrooms) * 100, 2)
    
    def _calculate_avg_case_duration(self):
        """Calculate average case duration in days"""
        completed_cases = Case.objects.filter(
            status='closed',
            closed_at__isnull=False
        ).annotate(
            duration=F('closed_at') - F('created_at')
        )
        
        if not completed_cases.exists():
            return 0.0
        
        avg_duration = completed_cases.aggregate(
            avg=Avg('duration')
        )['avg']
        
        return round(avg_duration.days if avg_duration else 0, 1)
    
    def _get_recent_activities(self):
        """Get recent system activities"""
        recent_events = AnalyticsEvent.objects.select_related('user').order_by('-timestamp')[:10]
        
        activities = []
        for event in recent_events:
            activities.append({
                'type': event.event_type,
                'user': event.user.get_full_name() if event.user else 'System',
                'timestamp': event.timestamp,
                'description': self._format_event_description(event)
            })
        
        return activities
    
    def _format_event_description(self, event):
        """Format event description for display"""
        descriptions = {
            'case_created': 'Created a new case',
            'case_updated': 'Updated case information',
            'document_uploaded': 'Uploaded a document',
            'hearing_scheduled': 'Scheduled a hearing',
            'efiling_submitted': 'Submitted an e-filing',
            'login': 'Logged into the system',
            'logout': 'Logged out of the system'
        }
        return descriptions.get(event.event_type, event.event_type.replace('_', ' ').title())

class AnalyticsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AnalyticsEvent.objects.all()
    serializer_class = AnalyticsEventSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrManager]
    
    @action(detail=False, methods=['get'])
    def case_analytics(self, request):
        """Get comprehensive case analytics"""
        cache_key = "case_analytics"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        analytics_data = {
            'cases_by_month': self._get_cases_by_month(),
            'cases_by_status': self._get_cases_by_status(),
            'cases_by_type': self._get_cases_by_type(),
            'cases_by_court': self._get_cases_by_court(),
            'avg_resolution_time': self._get_avg_resolution_time(),
            'case_trends': self._get_case_trends(),
            'top_case_types': self._get_top_case_types()
        }
        
        # Cache for 1 hour
        cache.set(cache_key, analytics_data, 3600)
        
        serializer = CaseAnalyticsSerializer(analytics_data)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def judge_performance(self, request):
        """Get judge performance analytics"""
        judge_id = request.query_params.get('judge_id')
        
        if judge_id:
            judges = User.objects.filter(id=judge_id, user_type='judge')
        else:
            judges = User.objects.filter(user_type='judge', is_active_judge=True)
        
        performance_data = []
        
        for judge in judges:
            judge_data = {
                'judge_id': judge.id,
                'judge_name': judge.user.get_full_name(),
                'total_cases': judge.assigned_cases.count(),
                'active_cases': judge.assigned_cases.filter(status__in=['filed', 'in_progress']).count(),
                'completed_cases': judge.assigned_cases.filter(status='closed').count(),
                'avg_case_duration': self._calculate_judge_avg_duration(judge),
                'hearing_punctuality': self._calculate_hearing_punctuality(judge),
                'case_resolution_rate': self._calculate_resolution_rate(judge),
                'workload_score': self._calculate_workload_score(judge),
                'performance_trend': self._get_judge_performance_trend(judge)
            }
            performance_data.append(judge_data)
        
        if judge_id and performance_data:
            serializer = JudgePerformanceSerializer(performance_data[0])
        else:
            serializer = JudgePerformanceSerializer(performance_data, many=True)
        
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def court_efficiency(self, request):
        """Get court efficiency metrics"""
        court_id = request.query_params.get('court_id')
        
        if court_id:
            courts = Court.objects.filter(id=court_id)
        else:
            courts = Court.objects.filter(is_active=True)
        
        efficiency_data = []
        
        for court in courts:
            court_data = {
                'court_id': court.id,
                'court_name': court.name,
                'total_hearings': self._get_court_total_hearings(court),
                'completed_hearings': self._get_court_completed_hearings(court),
                'cancelled_hearings': self._get_court_cancelled_hearings(court),
                'avg_hearing_duration': self._get_avg_hearing_duration(court),
                'courtroom_utilization': self._get_courtroom_utilization(court),
                'case_throughput': self._get_case_throughput(court),
                'efficiency_score': self._calculate_efficiency_score(court),
                'monthly_trends': self._get_court_monthly_trends(court)
            }
            efficiency_data.append(court_data)
        
        if court_id and efficiency_data:
            serializer = CourtEfficiencySerializer(efficiency_data[0])
        else:
            serializer = CourtEfficiencySerializer(efficiency_data, many=True)
        
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def export_report(self, request):
        """Export analytics data to various formats"""
        report_type = request.data.get('report_type')
        export_format = request.data.get('format', 'csv')
        parameters = request.data.get('parameters', {})
        
        # Generate report data
        if report_type == 'case_analytics':
            data = self._get_case_analytics_export_data(parameters)
        elif report_type == 'judge_performance':
            data = self._get_judge_performance_export_data(parameters)
        elif report_type == 'court_efficiency':
            data = self._get_court_efficiency_export_data(parameters)
        else:
            return Response({'error': 'Invalid report type'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Generate file based on format
        if export_format == 'csv':
            return self._export_csv(data, report_type)
        elif export_format == 'pdf':
            return self._export_pdf(data, report_type)
        elif export_format == 'json':
            return self._export_json(data, report_type)
        else:
            return Response({'error': 'Invalid export format'}, status=status.HTTP_400_BAD_REQUEST)
    
    def _export_csv(self, data, report_type):
        """Export data as CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{report_type}_{timezone.now().strftime("%Y%m%d")}.csv"'
        
        if not data:
            return response
        
        writer = csv.DictWriter(response, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
        
        return response
    
    def _export_json(self, data, report_type):
        """Export data as JSON"""
        response = HttpResponse(content_type='application/json')
        response['Content-Disposition'] = f'attachment; filename="{report_type}_{timezone.now().strftime("%Y%m%d")}.json"'
        response.write(json.dumps(data, indent=2, default=str))
        
        return response

    # Helper methods for analytics calculations
    def _get_cases_by_month(self):
        """Get cases created by month for the last 12 months"""
        end_date = timezone.now()
        start_date = end_date - timedelta(days=365)
        
        cases_by_month = Case.objects.filter(
            created_at__gte=start_date
        ).extra(
            select={'month': "strftime('%%Y-%%m', created_at)"}
        ).values('month').annotate(count=Count('id')).order_by('month')
        
        return {item['month']: item['count'] for item in cases_by_month}
    
    def _get_cases_by_status(self):
        """Get cases by status distribution"""
        cases_by_status = Case.objects.values('status').annotate(
            count=Count('id')
        ).order_by('-count')
        
        return {item['status']: item['count'] for item in cases_by_status}
    
    def _calculate_judge_avg_duration(self, judge):
        """Calculate average case duration for a judge"""
        completed_cases = judge.assigned_cases.filter(
            status='closed',
            closed_at__isnull=False
        ).annotate(
            duration=F('closed_at') - F('created_at')
        )
        
        if not completed_cases.exists():
            return 0.0
        
        avg_duration = completed_cases.aggregate(avg=Avg('duration'))['avg']
        return round(avg_duration.days if avg_duration else 0, 1)
    
    def _calculate_workload_score(self, judge):
        """Calculate workload score for a judge (0-100)"""
        active_cases = judge.assigned_cases.filter(status__in=['filed', 'in_progress']).count()
        avg_active_cases = Case.objects.filter(
            status__in=['filed', 'in_progress']
        ).count() / max(User.objects.filter(user_type='judge', is_active_judge=True).count(), 1)
        
        if avg_active_cases == 0:
            return 50.0
        
        score = (active_cases / avg_active_cases) * 50
        return min(round(score, 1), 100.0)

class ReportInstanceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ReportInstance.objects.all()
    serializer_class = ReportInstanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter reports based on user permissions"""
        if self.request.user.user_type in ['admin', 'registrar']:
            return self.queryset
        else:
            return self.queryset.filter(generated_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def export(self, request, pk=None):
        """Export report instance to file"""
        report_instance = self.get_object()
        export_format = request.data.get('format', 'pdf')
        
        # Create export record
        export_record = ReportExport.objects.create(
            report_instance=report_instance,
            format=export_format,
            exported_by=request.user,
            expires_at=timezone.now() + timedelta(days=7)
        )
        
        # Generate file based on format
        if export_format == 'pdf':
            file_content = self._generate_pdf_report(report_instance)
            content_type = 'application/pdf'
        elif export_format == 'excel':
            file_content = self._generate_excel_report(report_instance)
            content_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        else:
            return Response({'error': 'Unsupported format'}, status=status.HTTP_400_BAD_REQUEST)
        
        response = HttpResponse(file_content, content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="report_{report_instance.id}.{export_format}"'
        
        # Update export record
        export_record.file_size = len(file_content)
        export_record.download_count = 1
        export_record.save()
        
        return response
