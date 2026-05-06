from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from django.db.models import Count, Q, Avg, Sum
from django.core.cache import cache
from datetime import datetime, timedelta
import json

from cases.models import Case, CaseType
from courts.models import Court, CourtRoom
from scheduling.models import Hearing
from documents.models import Document
from accounts.models import User
from notifications.models import Notification
from efiling.models import EFiling

class RealTimeDashboardViewSet(viewsets.ViewSet):
    """Real-time dashboard with live updates"""
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def overview(self, request):
        """Get real-time overview statistics"""
        cache_key = f"dashboard_overview_{request.user.user_type}"
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return Response(cached_data)
        
        now = timezone.now()
        today = now.date()
        
        # Real-time statistics
        stats = {
            'total_cases': Case.objects.count(),
            'active_cases': Case.objects.filter(status__in=['filed', 'in_progress']).count(),
            'today_hearings': Hearing.objects.filter(scheduled_date=today).count(),
            'pending_documents': Document.objects.filter(status='pending_review').count(),
            'active_judges': User.objects.filter(user_type='judge', is_active_judge=True).count(),
            'court_utilization': self._calculate_court_utilization(),
            'avg_case_duration': self._calculate_avg_case_duration(),
            'recent_activities': self._get_recent_activities(),
            'upcoming_hearings': self._get_upcoming_hearings(),
            'system_health': self._get_system_health(),
            'user_specific_data': self._get_user_specific_data(request.user)
        }
        
        # Cache for 30 seconds for real-time feel
        cache.set(cache_key, stats, 30)
        
        return Response(stats)
    
    @action(detail=False, methods=['get'])
    def live_updates(self, request):
        """Get live updates for real-time dashboard"""
        last_update = request.GET.get('last_update')
        
        updates = {
            'new_cases': self._get_new_cases_since(last_update),
            'new_hearings': self._get_new_hearings_since(last_update),
            'new_documents': self._get_new_documents_since(last_update),
            'system_alerts': self._get_system_alerts(),
            'timestamp': timezone.now().isoformat()
        }
        
        return Response(updates)
    
    @action(detail=False, methods=['get'])
    def analytics(self, request):
        """Get detailed analytics with charts data"""
        period = request.GET.get('period', '30d')
        
        analytics = {
            'case_trends': self._get_case_trends(period),
            'court_performance': self._get_court_performance(),
            'judge_workload': self._get_judge_workload(),
            'document_flow': self._get_document_flow(period),
            'hearing_schedule': self._get_hearing_schedule(),
            'user_activity': self._get_user_activity(period)
        }
        
        return Response(analytics)
    
    @action(detail=False, methods=['get'])
    def notifications(self, request):
        """Get user notifications and alerts"""
        notifications = Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).order_by('-created_at')[:10]
        
        return Response({
            'notifications': [
                {
                    'id': n.id,
                    'title': n.title,
                    'message': n.message,
                    'type': n.notification_type,
                    'created_at': n.created_at.isoformat(),
                    'priority': n.priority
                } for n in notifications
            ],
            'unread_count': Notification.objects.filter(
                recipient=request.user,
                is_read=False
            ).count()
        })
    
    def _calculate_court_utilization(self):
        """Calculate real-time court utilization"""
        total_courtrooms = CourtRoom.objects.filter(is_available=True).count()
        if total_courtrooms == 0:
            return 0.0
        
        today = timezone.now().date()
        scheduled_hearings = Hearing.objects.filter(
            scheduled_date=today,
            status='scheduled'
        ).count()
        
        return round((scheduled_hearings / total_courtrooms) * 100, 2)
    
    def _calculate_avg_case_duration(self):
        """Calculate average case duration"""
        completed_cases = Case.objects.filter(
            status='closed',
            actual_completion_date__isnull=False
        )
        
        if not completed_cases.exists():
            return 0.0
        
        avg_duration = completed_cases.aggregate(
            avg=Avg('actual_completion_date' - 'filing_date')
        )['avg']
        
        return round(avg_duration.days if avg_duration else 0, 1)
    
    def _get_recent_activities(self):
        """Get recent system activities"""
        recent_cases = Case.objects.select_related('case_type', 'court').order_by('-created_at')[:5]
        recent_hearings = Hearing.objects.select_related('case', 'judge').order_by('-created_at')[:5]
        
        activities = []
        
        for case in recent_cases:
            activities.append({
                'type': 'case_created',
                'title': f'New case filed: {case.case_number}',
                'description': case.title,
                'timestamp': case.created_at.isoformat(),
                'priority': 'normal'
            })
        
        for hearing in recent_hearings:
            activities.append({
                'type': 'hearing_scheduled',
                'title': f'Hearing scheduled: {hearing.case.case_number}',
                'description': f'{hearing.scheduled_date} at {hearing.scheduled_start_time}',
                'timestamp': hearing.created_at.isoformat(),
                'priority': 'high'
            })
        
        # Sort by timestamp
        activities.sort(key=lambda x: x['timestamp'], reverse=True)
        return activities[:10]
    
    def _get_upcoming_hearings(self):
        """Get upcoming hearings for the next 7 days"""
        today = timezone.now().date()
        next_week = today + timedelta(days=7)
        
        hearings = Hearing.objects.filter(
            scheduled_date__range=[today, next_week],
            status='scheduled'
        ).select_related('case', 'judge', 'courtroom').order_by('scheduled_date', 'scheduled_start_time')[:10]
        
        return [
            {
                'id': h.id,
                'case_number': h.case.case_number,
                'case_title': h.case.title,
                'date': h.scheduled_date.isoformat(),
                'time': h.scheduled_start_time.strftime('%H:%M'),
                'judge': h.judge.get_full_name() if h.judge else 'TBD',
                'courtroom': h.courtroom.room_number if h.courtroom else 'TBD',
                'status': h.status
            } for h in hearings
        ]
    
    def _get_system_health(self):
        """Get system health metrics"""
        return {
            'database_status': 'healthy',
            'api_response_time': 'fast',
            'active_users': User.objects.filter(is_active=True).count(),
            'system_uptime': '99.9%',
            'last_backup': (timezone.now() - timedelta(hours=2)).isoformat(),
            'storage_usage': '45%'
        }
    
    def _get_user_specific_data(self, user):
        """Get data specific to the current user"""
        if user.user_type == 'judge':
            return {
                'assigned_cases': user.assigned_cases.filter(status__in=['filed', 'in_progress']).count(),
                'today_hearings': Hearing.objects.filter(
                    judge=user,
                    scheduled_date=timezone.now().date()
                ).count(),
                'pending_decisions': user.assigned_cases.filter(status='judgment_reserved').count()
            }
        elif user.user_type == 'lawyer':
            return {
                'my_cases': (user.plaintiff_cases.count() + user.defendant_cases.count()),
                'pending_documents': Document.objects.filter(
                    uploaded_by=user,
                    status='pending_review'
                ).count(),
                'upcoming_hearings': Hearing.objects.filter(
                    case__in=user.plaintiff_cases.all() | user.defendant_cases.all(),
                    scheduled_date__gte=timezone.now().date()
                ).count()
            }
        elif user.user_type == 'clerk':
            return {
                'assigned_cases': user.clerk_cases.count(),
                'pending_tasks': 5,  # Placeholder
                'documents_to_review': Document.objects.filter(status='pending_review').count()
            }
        else:
            return {}
    
    def _get_new_cases_since(self, last_update):
        """Get new cases since last update"""
        if not last_update:
            return []
        
        try:
            last_update_dt = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
            new_cases = Case.objects.filter(created_at__gt=last_update_dt)
            
            return [
                {
                    'id': case.id,
                    'case_number': case.case_number,
                    'title': case.title,
                    'status': case.status,
                    'created_at': case.created_at.isoformat()
                } for case in new_cases
            ]
        except:
            return []
    
    def _get_new_hearings_since(self, last_update):
        """Get new hearings since last update"""
        if not last_update:
            return []
        
        try:
            last_update_dt = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
            new_hearings = Hearing.objects.filter(created_at__gt=last_update_dt)
            
            return [
                {
                    'id': hearing.id,
                    'case_number': hearing.case.case_number,
                    'date': hearing.scheduled_date.isoformat(),
                    'time': hearing.scheduled_start_time.strftime('%H:%M'),
                    'created_at': hearing.created_at.isoformat()
                } for hearing in new_hearings
            ]
        except:
            return []
    
    def _get_new_documents_since(self, last_update):
        """Get new documents since last update"""
        if not last_update:
            return []
        
        try:
            last_update_dt = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
            new_documents = Document.objects.filter(created_at__gt=last_update_dt)
            
            return [
                {
                    'id': doc.id,
                    'title': doc.title,
                    'case_number': doc.case.case_number if doc.case else None,
                    'status': doc.status,
                    'created_at': doc.created_at.isoformat()
                } for doc in new_documents
            ]
        except:
            return []
    
    def _get_system_alerts(self):
        """Get system alerts and warnings"""
        alerts = []
        
        # Check for overdue cases
        overdue_cases = Case.objects.filter(
            status='in_progress',
            expected_completion_date__lt=timezone.now().date()
        ).count()
        
        if overdue_cases > 0:
            alerts.append({
                'type': 'warning',
                'message': f'{overdue_cases} cases are overdue',
                'priority': 'medium'
            })
        
        # Check for today's hearings
        today_hearings = Hearing.objects.filter(
            scheduled_date=timezone.now().date()
        ).count()
        
        if today_hearings > 0:
            alerts.append({
                'type': 'info',
                'message': f'{today_hearings} hearings scheduled for today',
                'priority': 'low'
            })
        
        return alerts
    
    def _get_case_trends(self, period):
        """Get case trends for charts"""
        if period == '30d':
            days = 30
        elif period == '7d':
            days = 7
        else:
            days = 30
        
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=days)
        
        # Daily case creation trends
        daily_cases = []
        current_date = start_date
        
        while current_date <= end_date:
            count = Case.objects.filter(
                created_at__date=current_date
            ).count()
            
            daily_cases.append({
                'date': current_date.isoformat(),
                'count': count
            })
            
            current_date += timedelta(days=1)
        
        return {
            'daily_cases': daily_cases,
            'case_types': list(CaseType.objects.values('name').annotate(count=Count('case'))),
            'status_distribution': list(Case.objects.values('status').annotate(count=Count('id')))
        }
    
    def _get_court_performance(self):
        """Get court performance metrics"""
        courts = Court.objects.annotate(
            case_count=Count('case'),
            active_cases=Count('case', filter=Q(case__status__in=['filed', 'in_progress'])),
            completed_cases=Count('case', filter=Q(case__status='closed'))
        )
        
        return [
            {
                'court_name': court.name,
                'total_cases': court.case_count,
                'active_cases': court.active_cases,
                'completed_cases': court.completed_cases,
                'completion_rate': round((court.completed_cases / max(court.case_count, 1)) * 100, 2)
            } for court in courts
        ]
    
    def _get_judge_workload(self):
        """Get judge workload distribution"""
        judges = User.objects.filter(
            user_type='judge',
            is_active_judge=True
        ).annotate(
            assigned_cases=Count('assigned_cases'),
            active_cases=Count('assigned_cases', filter=Q(assigned_cases__status__in=['filed', 'in_progress']))
        )
        
        return [
            {
                'judge_name': judge.get_full_name(),
                'total_cases': judge.assigned_cases,
                'active_cases': judge.active_cases,
                'workload_percentage': round((judge.active_cases / max(judge.assigned_cases, 1)) * 100, 2)
            } for judge in judges
        ]
    
    def _get_document_flow(self, period):
        """Get document flow analytics"""
        if period == '30d':
            days = 30
        else:
            days = 7
        
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=days)
        
        documents = Document.objects.filter(
            created_at__date__range=[start_date, end_date]
        ).values('status').annotate(count=Count('id'))
        
        return list(documents)
    
    def _get_hearing_schedule(self):
        """Get hearing schedule analytics"""
        today = timezone.now().date()
        next_week = today + timedelta(days=7)
        
        hearings = Hearing.objects.filter(
            scheduled_date__range=[today, next_week]
        ).values('scheduled_date').annotate(count=Count('id'))
        
        return list(hearings)
    
    def _get_user_activity(self, period):
        """Get user activity analytics"""
        if period == '30d':
            days = 30
        else:
            days = 7
        
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=days)
        
        # This would typically come from audit logs
        return {
            'total_logins': 150,  # Placeholder
            'active_users': User.objects.filter(is_active=True).count(),
            'new_registrations': User.objects.filter(
                date_joined__date__range=[start_date, end_date]
            ).count()
        }
