"""
Real-time Analytics Service
Provides real-time monitoring, analytics, and predictive insights for the JMS system
"""

import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from django.core.cache import cache
from django.db.models import Count, Avg, Q, F
from django.utils import timezone
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
import joblib
import os

logger = logging.getLogger(__name__)

class RealTimeAnalytics:
    """
    Real-time analytics service for monitoring and insights
    """
    
    def __init__(self):
        self.channel_layer = get_channel_layer()
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get real-time system metrics"""
        try:
            from cases.models import Case
            from documents.models import Document
            from efiling.models import EFiling
            from accounts.models import User
            
            now = timezone.now()
            today = now.date()
            last_week = today - timedelta(days=7)
            last_month = today - timedelta(days=30)
            
            metrics = {
                'timestamp': now.isoformat(),
                'cases': {
                    'total': Case.objects.count(),
                    'active': Case.objects.filter(status__in=['filed', 'pending', 'in_progress']).count(),
                    'new_today': Case.objects.filter(filing_date__date=today).count(),
                    'new_this_week': Case.objects.filter(filing_date__date__gte=last_week).count(),
                    'new_this_month': Case.objects.filter(filing_date__date__gte=last_month).count(),
                    'by_status': dict(Case.objects.values_list('status').annotate(count=Count('id')))
                },
                'documents': {
                    'total': Document.objects.count(),
                    'uploaded_today': Document.objects.filter(created_at__date=today).count(),
                    'pending_review': Document.objects.filter(status='under_review').count(),
                    'by_type': dict(Document.objects.values_list('document_type__name').annotate(count=Count('id')))
                },
                'efilings': {
                    'total': EFiling.objects.count(),
                    'submitted_today': EFiling.objects.filter(submission_date__date=today).count(),
                    'pending_review': EFiling.objects.filter(status='under_review').count(),
                    'by_status': dict(EFiling.objects.values_list('status').annotate(count=Count('id')))
                },
                'users': {
                    'total': User.objects.count(),
                    'active_today': User.objects.filter(last_login__date=today).count(),
                    'by_type': dict(User.objects.values_list('user_type').annotate(count=Count('id')))
                },
                'performance': {
                    'avg_case_processing_time': self._calculate_avg_case_processing_time(),
                    'avg_document_review_time': self._calculate_avg_document_review_time(),
                    'system_uptime': self._get_system_uptime()
                }
            }
            
            # Cache metrics for 5 minutes
            cache.set('system_metrics', metrics, 300)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting system metrics: {str(e)}")
            return {}
    
    def get_case_analytics(self, court_id: Optional[int] = None, 
                          date_from: Optional[datetime] = None,
                          date_to: Optional[datetime] = None) -> Dict[str, Any]:
        """Get detailed case analytics"""
        try:
            from cases.models import Case
            from courts.models import Court
            
            queryset = Case.objects.all()
            
            if court_id:
                queryset = queryset.filter(court_id=court_id)
            
            if date_from:
                queryset = queryset.filter(filing_date__gte=date_from)
            
            if date_to:
                queryset = queryset.filter(filing_date__lte=date_to)
            
            analytics = {
                'total_cases': queryset.count(),
                'case_distribution': {
                    'by_type': dict(queryset.values_list('case_type__name').annotate(count=Count('id'))),
                    'by_status': dict(queryset.values_list('status').annotate(count=Count('id'))),
                    'by_priority': dict(queryset.values_list('priority').annotate(count=Count('id'))),
                    'by_court': dict(queryset.values_list('court__name').annotate(count=Count('id')))
                },
                'processing_times': {
                    'avg_days_to_completion': self._calculate_avg_case_completion_time(queryset),
                    'avg_days_by_case_type': self._calculate_avg_completion_by_case_type(queryset),
                    'avg_days_by_court': self._calculate_avg_completion_by_court(queryset)
                },
                'trends': {
                    'monthly_filing_trend': self._get_monthly_filing_trend(queryset),
                    'status_transition_trend': self._get_status_transition_trend(queryset)
                }
            }
            
            return analytics
            
        except Exception as e:
            logger.error(f"Error getting case analytics: {str(e)}")
            return {}
    
    def predict_case_outcome(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        """Predict case outcome using machine learning"""
        try:
            # Load trained model
            model_path = os.path.join(settings.BASE_DIR, 'analytics', 'models', 'case_outcome_predictor.pkl')
            
            if not os.path.exists(model_path):
                return {
                    'success': False,
                    'error': 'Prediction model not available',
                    'predicted_outcome': None,
                    'confidence': 0.0
                }
            
            model = joblib.load(model_path)
            scaler = joblib.load(model_path.replace('.pkl', '_scaler.pkl'))
            
            # Prepare features
            features = self._extract_case_features(case_data)
            features_scaled = scaler.transform([features])
            
            # Make prediction
            prediction = model.predict(features_scaled)[0]
            confidence = model.predict_proba(features_scaled)[0].max()
            
            return {
                'success': True,
                'predicted_outcome': prediction,
                'confidence': float(confidence),
                'model_version': '1.0',
                'features_used': list(features.keys())
            }
            
        except Exception as e:
            logger.error(f"Error predicting case outcome: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'predicted_outcome': None,
                'confidence': 0.0
            }
    
    def get_judge_performance_metrics(self, judge_id: Optional[int] = None,
                                    date_from: Optional[datetime] = None,
                                    date_to: Optional[datetime] = None) -> Dict[str, Any]:
        """Get judge performance metrics"""
        try:
            from cases.models import Case
            from accounts.models import User
            
            queryset = Case.objects.filter(assigned_judge__isnull=False)
            
            if judge_id:
                queryset = queryset.filter(assigned_judge_id=judge_id)
            
            if date_from:
                queryset = queryset.filter(filing_date__gte=date_from)
            
            if date_to:
                queryset = queryset.filter(filing_date__lte=date_to)
            
            performance_metrics = {
                'total_cases_assigned': queryset.count(),
                'cases_completed': queryset.filter(status='decided').count(),
                'avg_completion_time': self._calculate_avg_judge_completion_time(queryset),
                'case_distribution': {
                    'by_status': dict(queryset.values_list('status').annotate(count=Count('id'))),
                    'by_type': dict(queryset.values_list('case_type__name').annotate(count=Count('id')))
                },
                'efficiency_score': self._calculate_judge_efficiency_score(queryset),
                'workload_distribution': self._get_judge_workload_distribution()
            }
            
            return performance_metrics
            
        except Exception as e:
            logger.error(f"Error getting judge performance metrics: {str(e)}")
            return {}
    
    def send_real_time_update(self, update_type: str, data: Dict[str, Any]):
        """Send real-time update to connected clients"""
        try:
            message = {
                'type': 'analytics.update',
                'update_type': update_type,
                'data': data,
                'timestamp': timezone.now().isoformat()
            }
            
            async_to_sync(self.channel_layer.group_send)(
                'analytics_updates',
                message
            )
            
        except Exception as e:
            logger.error(f"Error sending real-time update: {str(e)}")
    
    def _calculate_avg_case_processing_time(self) -> float:
        """Calculate average case processing time"""
        try:
            from cases.models import Case
            
            completed_cases = Case.objects.filter(
                status='decided',
                actual_completion_date__isnull=False
            )
            
            if not completed_cases.exists():
                return 0.0
            
            total_days = 0
            count = 0
            
            for case in completed_cases:
                if case.filing_date and case.actual_completion_date:
                    days = (case.actual_completion_date - case.filing_date.date()).days
                    total_days += days
                    count += 1
            
            return total_days / count if count > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Error calculating avg case processing time: {str(e)}")
            return 0.0
    
    def _calculate_avg_document_review_time(self) -> float:
        """Calculate average document review time"""
        try:
            from documents.models import Document
            
            reviewed_docs = Document.objects.filter(
                status='approved',
                reviewed_at__isnull=False
            )
            
            if not reviewed_docs.exists():
                return 0.0
            
            total_hours = 0
            count = 0
            
            for doc in reviewed_docs:
                if doc.created_at and doc.reviewed_at:
                    hours = (doc.reviewed_at - doc.created_at).total_seconds() / 3600
                    total_hours += hours
                    count += 1
            
            return total_hours / count if count > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Error calculating avg document review time: {str(e)}")
            return 0.0
    
    def _get_system_uptime(self) -> float:
        """Get system uptime percentage"""
        try:
            # This would typically come from system monitoring
            # For now, return a placeholder value
            return 99.9
        except Exception as e:
            logger.error(f"Error getting system uptime: {str(e)}")
            return 0.0
    
    def _calculate_avg_case_completion_time(self, queryset) -> float:
        """Calculate average completion time for a case queryset"""
        try:
            completed_cases = queryset.filter(
                status='decided',
                actual_completion_date__isnull=False
            )
            
            if not completed_cases.exists():
                return 0.0
            
            total_days = 0
            count = 0
            
            for case in completed_cases:
                if case.filing_date and case.actual_completion_date:
                    days = (case.actual_completion_date - case.filing_date.date()).days
                    total_days += days
                    count += 1
            
            return total_days / count if count > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Error calculating avg case completion time: {str(e)}")
            return 0.0
    
    def _calculate_avg_completion_by_case_type(self, queryset) -> Dict[str, float]:
        """Calculate average completion time by case type"""
        try:
            case_types = queryset.values_list('case_type__name', flat=True).distinct()
            result = {}
            
            for case_type in case_types:
                type_queryset = queryset.filter(case_type__name=case_type)
                avg_time = self._calculate_avg_case_completion_time(type_queryset)
                result[case_type] = avg_time
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating avg completion by case type: {str(e)}")
            return {}
    
    def _calculate_avg_completion_by_court(self, queryset) -> Dict[str, float]:
        """Calculate average completion time by court"""
        try:
            courts = queryset.values_list('court__name', flat=True).distinct()
            result = {}
            
            for court in courts:
                court_queryset = queryset.filter(court__name=court)
                avg_time = self._calculate_avg_case_completion_time(court_queryset)
                result[court] = avg_time
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating avg completion by court: {str(e)}")
            return {}
    
    def _get_monthly_filing_trend(self, queryset) -> List[Dict[str, Any]]:
        """Get monthly filing trend"""
        try:
            from django.db.models.functions import TruncMonth
            
            monthly_data = queryset.annotate(
                month=TruncMonth('filing_date')
            ).values('month').annotate(
                count=Count('id')
            ).order_by('month')
            
            return [
                {
                    'month': item['month'].strftime('%Y-%m'),
                    'count': item['count']
                }
                for item in monthly_data
            ]
            
        except Exception as e:
            logger.error(f"Error getting monthly filing trend: {str(e)}")
            return []
    
    def _get_status_transition_trend(self, queryset) -> Dict[str, Any]:
        """Get case status transition trend"""
        try:
            # This would require tracking status changes over time
            # For now, return current status distribution
            return dict(queryset.values_list('status').annotate(count=Count('id')))
            
        except Exception as e:
            logger.error(f"Error getting status transition trend: {str(e)}")
            return {}
    
    def _extract_case_features(self, case_data: Dict[str, Any]) -> List[float]:
        """Extract features for case outcome prediction"""
        try:
            # Extract relevant features from case data
            features = [
                float(case_data.get('case_type_id', 0)),
                float(case_data.get('court_id', 0)),
                float(case_data.get('priority_level', 0)),
                float(case_data.get('filing_fee', 0)),
                float(case_data.get('has_lawyer', 0)),
                float(case_data.get('case_complexity', 0)),
                float(case_data.get('number_of_parties', 0)),
                float(case_data.get('number_of_documents', 0))
            ]
            
            return features
            
        except Exception as e:
            logger.error(f"Error extracting case features: {str(e)}")
            return [0.0] * 8  # Return default features
    
    def _calculate_avg_judge_completion_time(self, queryset) -> float:
        """Calculate average completion time for judge cases"""
        return self._calculate_avg_case_completion_time(queryset)
    
    def _calculate_judge_efficiency_score(self, queryset) -> float:
        """Calculate judge efficiency score"""
        try:
            total_cases = queryset.count()
            completed_cases = queryset.filter(status='decided').count()
            
            if total_cases == 0:
                return 0.0
            
            completion_rate = completed_cases / total_cases
            avg_time = self._calculate_avg_case_completion_time(queryset)
            
            # Simple efficiency score based on completion rate and time
            # Higher completion rate and lower time = higher efficiency
            efficiency = (completion_rate * 0.7) + (max(0, 1 - avg_time/365) * 0.3)
            
            return min(100.0, efficiency * 100)
            
        except Exception as e:
            logger.error(f"Error calculating judge efficiency score: {str(e)}")
            return 0.0
    
    def _get_judge_workload_distribution(self) -> Dict[str, Any]:
        """Get judge workload distribution"""
        try:
            from cases.models import Case
            from accounts.models import User
            
            judges = User.objects.filter(user_type='judge')
            workload = {}
            
            for judge in judges:
                case_count = Case.objects.filter(assigned_judge=judge).count()
                workload[judge.get_full_name()] = case_count
            
            return workload
            
        except Exception as e:
            logger.error(f"Error getting judge workload distribution: {str(e)}")
            return {}

# Global analytics instance
analytics_service = RealTimeAnalytics()

# Convenience functions
def get_system_metrics() -> Dict[str, Any]:
    """Get current system metrics"""
    return analytics_service.get_system_metrics()

def get_case_analytics(court_id: Optional[int] = None) -> Dict[str, Any]:
    """Get case analytics"""
    return analytics_service.get_case_analytics(court_id=court_id)

def predict_case_outcome(case_data: Dict[str, Any]) -> Dict[str, Any]:
    """Predict case outcome"""
    return analytics_service.predict_case_outcome(case_data)

def send_analytics_update(update_type: str, data: Dict[str, Any]):
    """Send real-time analytics update"""
    analytics_service.send_real_time_update(update_type, data)
