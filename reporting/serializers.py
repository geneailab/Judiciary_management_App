from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db.models import Count, Avg, Sum, Q
from django.utils import timezone
from datetime import timedelta, datetime
from .models import (
    ReportTemplate, ReportInstance, DashboardWidget, 
    AnalyticsEvent, PerformanceMetric, ScheduledReport, ReportExport
)
from cases.models import Case
from courts.models import Court
from accounts.models import User
from scheduling.models import Hearing
from documents.models import Document

User = get_user_model()

class ReportTemplateSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = ReportTemplate
        fields = '__all__'
        read_only_fields = ('created_by', 'created_at', 'updated_at')

class ReportInstanceSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source='template.name', read_only=True)
    generated_by_name = serializers.CharField(source='generated_by.get_full_name', read_only=True)
    
    class Meta:
        model = ReportInstance
        fields = '__all__'
        read_only_fields = ('generated_by', 'generated_at', 'status', 'data', 'error_message')

class DashboardWidgetSerializer(serializers.ModelSerializer):
    data = serializers.SerializerMethodField()
    
    class Meta:
        model = DashboardWidget
        fields = '__all__'
        read_only_fields = ('created_by', 'created_at', 'updated_at')
    
    def get_data(self, obj):
        """Generate widget data based on configuration"""
        try:
            if obj.widget_type == 'metric':
                return self._get_metric_data(obj)
            elif obj.widget_type == 'chart':
                return self._get_chart_data(obj)
            elif obj.widget_type == 'table':
                return self._get_table_data(obj)
            elif obj.widget_type == 'gauge':
                return self._get_gauge_data(obj)
            elif obj.widget_type == 'progress':
                return self._get_progress_data(obj)
            elif obj.widget_type == 'list':
                return self._get_list_data(obj)
            return {}
        except Exception as e:
            return {'error': str(e)}
    
    def _get_metric_data(self, widget):
        """Get metric card data"""
        config = widget.query_config
        metric_type = config.get('metric_type')
        
        if metric_type == 'total_cases':
            value = Case.objects.count()
            change = self._calculate_change(Case.objects, 'created_at')
        elif metric_type == 'active_cases':
            value = Case.objects.filter(status__in=['filed', 'in_progress']).count()
            change = self._calculate_change(
                Case.objects.filter(status__in=['filed', 'in_progress']), 'created_at'
            )
        elif metric_type == 'pending_hearings':
            value = Hearing.objects.filter(
                scheduled_date__gte=timezone.now(),
                status='scheduled'
            ).count()
            change = 0
        elif metric_type == 'documents_uploaded':
            value = Document.objects.count()
            change = self._calculate_change(Document.objects, 'created_at')
        else:
            value = 0
            change = 0
        
        return {
            'value': value,
            'change': change,
            'unit': config.get('unit', ''),
            'format': config.get('format', 'number')
        }
    
    def _get_chart_data(self, widget):
        """Get chart data"""
        config = widget.query_config
        chart_type = config.get('chart_type')
        
        if chart_type == 'cases_by_month':
            return self._get_cases_by_month()
        elif chart_type == 'cases_by_status':
            return self._get_cases_by_status()
        elif chart_type == 'hearings_by_court':
            return self._get_hearings_by_court()
        elif chart_type == 'judge_workload':
            return self._get_judge_workload()
        
        return {'labels': [], 'datasets': []}
    
    def _get_cases_by_month(self):
        """Get cases created by month for the last 12 months"""
        end_date = timezone.now()
        start_date = end_date - timedelta(days=365)
        
        cases_by_month = Case.objects.filter(
            created_at__gte=start_date
        ).extra(
            select={'month': "strftime('%%Y-%%m', created_at)"}
        ).values('month').annotate(count=Count('id')).order_by('month')
        
        labels = [item['month'] for item in cases_by_month]
        data = [item['count'] for item in cases_by_month]
        
        return {
            'labels': labels,
            'datasets': [{
                'label': 'Cases Filed',
                'data': data,
                'backgroundColor': 'rgba(54, 162, 235, 0.2)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        }
    
    def _get_cases_by_status(self):
        """Get cases by status distribution"""
        cases_by_status = Case.objects.values('status').annotate(
            count=Count('id')
        ).order_by('-count')
        
        labels = [item['status'].replace('_', ' ').title() for item in cases_by_status]
        data = [item['count'] for item in cases_by_status]
        
        return {
            'labels': labels,
            'datasets': [{
                'label': 'Cases by Status',
                'data': data,
                'backgroundColor': [
                    'rgba(255, 99, 132, 0.2)',
                    'rgba(54, 162, 235, 0.2)',
                    'rgba(255, 205, 86, 0.2)',
                    'rgba(75, 192, 192, 0.2)',
                    'rgba(153, 102, 255, 0.2)',
                ],
                'borderColor': [
                    'rgba(255, 99, 132, 1)',
                    'rgba(54, 162, 235, 1)',
                    'rgba(255, 205, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(153, 102, 255, 1)',
                ],
                'borderWidth': 1
            }]
        }
    
    def _calculate_change(self, queryset, date_field):
        """Calculate percentage change from previous period"""
        now = timezone.now()
        current_month = queryset.filter(**{f'{date_field}__month': now.month}).count()
        previous_month = queryset.filter(**{f'{date_field}__month': now.month - 1}).count()
        
        if previous_month == 0:
            return 0
        
        return round(((current_month - previous_month) / previous_month) * 100, 1)
    
    def _get_hearings_by_court(self):
        """Get hearings by court distribution"""
        hearings_by_court = Hearing.objects.values(
            'courtroom__court__name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')
        
        labels = [item['courtroom__court__name'] for item in hearings_by_court]
        data = [item['count'] for item in hearings_by_court]
        
        return {
            'labels': labels,
            'datasets': [{
                'label': 'Hearings by Court',
                'data': data,
                'backgroundColor': [
                    'rgba(255, 99, 132, 0.2)',
                    'rgba(54, 162, 235, 0.2)',
                    'rgba(255, 205, 86, 0.2)',
                    'rgba(75, 192, 192, 0.2)',
                    'rgba(153, 102, 255, 0.2)',
                ],
                'borderColor': [
                    'rgba(255, 99, 132, 1)',
                    'rgba(54, 162, 235, 1)',
                    'rgba(255, 205, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(153, 102, 255, 1)',
                ],
                'borderWidth': 1
            }]
        }
    
    def _get_judge_workload(self):
        """Get judge workload distribution"""
        judge_workload = User.objects.filter(
            user_type='judge'
        ).annotate(
            case_count=Count('assigned_cases')
        ).values('first_name', 'last_name', 'case_count').order_by('-case_count')[:10]
        
        labels = [f"{item['first_name']} {item['last_name']}" for item in judge_workload]
        data = [item['case_count'] for item in judge_workload]
        
        return {
            'labels': labels,
            'datasets': [{
                'label': 'Judge Workload',
                'data': data,
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'borderColor': 'rgba(75, 192, 192, 1)',
                'borderWidth': 1
            }]
        }

class AnalyticsEventSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    
    class Meta:
        model = AnalyticsEvent
        fields = '__all__'
        read_only_fields = ('timestamp',)

class PerformanceMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = PerformanceMetric
        fields = '__all__'
        read_only_fields = ('calculated_at',)

class DashboardSummarySerializer(serializers.Serializer):
    """Dashboard summary data"""
    total_cases = serializers.IntegerField()
    active_cases = serializers.IntegerField()
    completed_cases = serializers.IntegerField()
    pending_hearings = serializers.IntegerField()
    total_documents = serializers.IntegerField()
    active_judges = serializers.IntegerField()
    court_utilization = serializers.FloatField()
    avg_case_duration = serializers.FloatField()
    recent_activities = serializers.ListField()
    performance_metrics = serializers.DictField()

class CaseAnalyticsSerializer(serializers.Serializer):
    """Case analytics data"""
    cases_by_month = serializers.DictField()
    cases_by_status = serializers.DictField()
    cases_by_type = serializers.DictField()
    cases_by_court = serializers.DictField()
    avg_resolution_time = serializers.FloatField()
    case_trends = serializers.DictField()
    top_case_types = serializers.ListField()

class JudgePerformanceSerializer(serializers.Serializer):
    """Judge performance analytics"""
    judge_id = serializers.IntegerField()
    judge_name = serializers.CharField()
    total_cases = serializers.IntegerField()
    active_cases = serializers.IntegerField()
    completed_cases = serializers.IntegerField()
    avg_case_duration = serializers.FloatField()
    hearing_punctuality = serializers.FloatField()
    case_resolution_rate = serializers.FloatField()
    workload_score = serializers.FloatField()
    performance_trend = serializers.DictField()

class CourtEfficiencySerializer(serializers.Serializer):
    """Court efficiency metrics"""
    court_id = serializers.IntegerField()
    court_name = serializers.CharField()
    total_hearings = serializers.IntegerField()
    completed_hearings = serializers.IntegerField()
    cancelled_hearings = serializers.IntegerField()
    avg_hearing_duration = serializers.FloatField()
    courtroom_utilization = serializers.FloatField()
    case_throughput = serializers.IntegerField()
    efficiency_score = serializers.FloatField()
    monthly_trends = serializers.DictField()
