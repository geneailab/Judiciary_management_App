from django.db.models import Q, Count, Avg
from django.utils import timezone
from django.core.cache import cache
from datetime import timedelta
import logging
import json

from .models import AIModel, CaseAnalysis, Prediction, AIRecommendation
from cases.models import Case, CaseType
from courts.models import Court
from scheduling.models import Hearing
from documents.models import Document

logger = logging.getLogger(__name__)


class CaseAnalysisService:
    """AI-powered case analysis service"""
    
    def __init__(self):
        self.cache_timeout = 3600  # 1 hour
    
    def analyze_case_complexity(self, case_id):
        """Analyze case complexity using AI"""
        cache_key = f"case_complexity_{case_id}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            return cached_result
        
        try:
            case = Case.objects.get(id=case_id)
            
            # Get AI model for complexity analysis
            model = self._get_ai_model('case_analysis', 'complexity_assessment')
            
            # Prepare input data
            input_data = self._prepare_complexity_input_data(case)
            
            # Perform analysis (mock AI processing)
            results = self._perform_complexity_analysis(input_data)
            
            # Save analysis results
            analysis = CaseAnalysis.objects.create(
                case=case,
                analysis_type='complexity_assessment',
                model_used=model,
                input_data=input_data,
                results=results,
                confidence_score=results.get('confidence', 0.0),
                processing_time=results.get('processing_time', 0.0)
            )
            
            # Cache results
            cache.set(cache_key, results, self.cache_timeout)
            
            return results
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error analyzing case complexity: {str(e)}")
            return {'error': 'Analysis failed'}
    
    def analyze_case_risk(self, case_id):
        """Analyze case risk factors using AI"""
        cache_key = f"case_risk_{case_id}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            return cached_result
        
        try:
            case = Case.objects.get(id=case_id)
            
            # Get AI model for risk analysis
            model = self._get_ai_model('case_analysis', 'risk_evaluation')
            
            # Prepare input data
            input_data = self._prepare_risk_input_data(case)
            
            # Perform analysis (mock AI processing)
            results = self._perform_risk_analysis(input_data)
            
            # Save analysis results
            analysis = CaseAnalysis.objects.create(
                case=case,
                analysis_type='risk_evaluation',
                model_used=model,
                input_data=input_data,
                results=results,
                confidence_score=results.get('confidence', 0.0),
                processing_time=results.get('processing_time', 0.0)
            )
            
            # Cache results
            cache.set(cache_key, results, self.cache_timeout)
            
            return results
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error analyzing case risk: {str(e)}")
            return {'error': 'Analysis failed'}
    
    def find_similar_cases(self, case_id, limit=10):
        """Find similar cases using AI similarity matching"""
        cache_key = f"similar_cases_{case_id}_{limit}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            return cached_result
        
        try:
            case = Case.objects.get(id=case_id)
            
            # Get AI model for similarity matching
            model = self._get_ai_model('similarity_matching', 'similar_case_finding')
            
            # Prepare input data
            input_data = self._prepare_similarity_input_data(case)
            
            # Perform similarity analysis (mock AI processing)
            results = self._perform_similarity_analysis(input_data, limit)
            
            # Save analysis results
            analysis = CaseAnalysis.objects.create(
                case=case,
                analysis_type='similar_case_finding',
                model_used=model,
                input_data=input_data,
                results=results,
                confidence_score=results.get('confidence', 0.0),
                processing_time=results.get('processing_time', 0.0)
            )
            
            # Cache results
            cache.set(cache_key, results, self.cache_timeout)
            
            return results
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error finding similar cases: {str(e)}")
            return {'error': 'Analysis failed'}
    
    def predict_case_outcome(self, case_id):
        """Predict case outcome using AI"""
        cache_key = f"case_outcome_{case_id}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            return cached_result
        
        try:
            case = Case.objects.get(id=case_id)
            
            # Get AI model for outcome prediction
            model = self._get_ai_model('predictive_analytics', 'outcome_prediction')
            
            # Prepare input data
            input_data = self._prepare_outcome_input_data(case)
            
            # Perform prediction (mock AI processing)
            results = self._perform_outcome_prediction(input_data)
            
            # Save analysis results
            analysis = CaseAnalysis.objects.create(
                case=case,
                analysis_type='outcome_prediction',
                model_used=model,
                input_data=input_data,
                results=results,
                confidence_score=results.get('confidence', 0.0),
                processing_time=results.get('processing_time', 0.0)
            )
            
            # Cache results
            cache.set(cache_key, results, self.cache_timeout)
            
            return results
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error predicting case outcome: {str(e)}")
            return {'error': 'Prediction failed'}
    
    def estimate_case_timeline(self, case_id):
        """Estimate case timeline using AI"""
        cache_key = f"case_timeline_{case_id}"
        cached_result = cache.get(cache_key)
        
        if cached_result:
            return cached_result
        
        try:
            case = Case.objects.get(id=case_id)
            
            # Get AI model for timeline estimation
            model = self._get_ai_model('predictive_analytics', 'timeline_estimation')
            
            # Prepare input data
            input_data = self._prepare_timeline_input_data(case)
            
            # Perform estimation (mock AI processing)
            results = self._perform_timeline_estimation(input_data)
            
            # Save analysis results
            analysis = CaseAnalysis.objects.create(
                case=case,
                analysis_type='timeline_estimation',
                model_used=model,
                input_data=input_data,
                results=results,
                confidence_score=results.get('confidence', 0.0),
                processing_time=results.get('processing_time', 0.0)
            )
            
            # Cache results
            cache.set(cache_key, results, self.cache_timeout)
            
            return results
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error estimating case timeline: {str(e)}")
            return {'error': 'Estimation failed'}
    
    def generate_case_recommendations(self, case_id):
        """Generate AI recommendations for a case"""
        try:
            case = Case.objects.get(id=case_id)
            
            # Get case analysis data
            complexity_analysis = self.analyze_case_complexity(case_id)
            risk_analysis = self.analyze_case_risk(case_id)
            outcome_prediction = self.predict_case_outcome(case_id)
            timeline_estimation = self.estimate_case_timeline(case_id)
            
            # Generate recommendations based on analysis
            recommendations = self._generate_recommendations(
                case, complexity_analysis, risk_analysis, 
                outcome_prediction, timeline_estimation
            )
            
            return recommendations
            
        except Case.DoesNotExist:
            return {'error': 'Case not found'}
        except Exception as e:
            logger.error(f"Error generating case recommendations: {str(e)}")
            return {'error': 'Recommendation generation failed'}
    
    def _get_ai_model(self, model_type, analysis_type):
        """Get appropriate AI model for analysis"""
        # In a real implementation, this would select the best model based on type and performance
        model, created = AIModel.objects.get_or_create(
            name=f"{analysis_type}_model",
            model_type=model_type,
            defaults={
                'version': '1.0',
                'description': f'AI model for {analysis_type}',
                'model_path': f'/models/{analysis_type}_model.pkl',
                'status': 'active'
            }
        )
        return model
    
    def _prepare_complexity_input_data(self, case):
        """Prepare input data for complexity analysis"""
        # Get case documents
        documents = Document.objects.filter(case=case)
        
        # Get case hearings
        hearings = Hearing.objects.filter(case=case)
        
        # Get case parties and their history
        plaintiff_cases = Case.objects.filter(plaintiff=case.plaintiff).count()
        defendant_cases = Case.objects.filter(defendant=case.defendant).count()
        
        return {
            'case_id': case.id,
            'case_type': case.case_type.name,
            'court': case.court.name,
            'plaintiff': case.plaintiff,
            'defendant': case.defendant,
            'case_description': case.description,
            'document_count': documents.count(),
            'hearing_count': hearings.count(),
            'plaintiff_case_history': plaintiff_cases,
            'defendant_case_history': defendant_cases,
            'case_age_days': (timezone.now() - case.created_at).days,
            'case_status': case.status
        }
    
    def _prepare_risk_input_data(self, case):
        """Prepare input data for risk analysis"""
        # Get case documents
        documents = Document.objects.filter(case=case)
        
        # Get case hearings
        hearings = Hearing.objects.filter(case=case)
        
        # Calculate risk factors
        risk_factors = {
            'case_id': case.id,
            'case_type': case.case_type.name,
            'court': case.court.name,
            'plaintiff': case.plaintiff,
            'defendant': case.defendant,
            'case_description': case.description,
            'document_count': documents.count(),
            'hearing_count': hearings.count(),
            'case_age_days': (timezone.now() - case.created_at).days,
            'case_status': case.status,
            'has_urgent_documents': documents.filter(priority='high').exists(),
            'has_confidential_documents': documents.filter(confidentiality_level='confidential').exists(),
            'hearing_delays': hearings.filter(status='adjourned').count(),
            'case_complexity_indicators': self._get_complexity_indicators(case)
        }
        
        return risk_factors
    
    def _prepare_similarity_input_data(self, case):
        """Prepare input data for similarity analysis"""
        return {
            'case_id': case.id,
            'case_type': case.case_type.name,
            'court': case.court.name,
            'plaintiff': case.plaintiff,
            'defendant': case.defendant,
            'case_description': case.description,
            'case_status': case.status,
            'case_creation_date': case.created_at.isoformat(),
            'case_features': self._extract_case_features(case)
        }
    
    def _prepare_outcome_input_data(self, case):
        """Prepare input data for outcome prediction"""
        # Get historical data for similar cases
        similar_cases = Case.objects.filter(
            case_type=case.case_type,
            court=case.court
        ).exclude(id=case.id)
        
        return {
            'case_id': case.id,
            'case_type': case.case_type.name,
            'court': case.court.name,
            'plaintiff': case.plaintiff,
            'defendant': case.defendant,
            'case_description': case.description,
            'case_status': case.status,
            'case_age_days': (timezone.now() - case.created_at).days,
            'similar_cases_count': similar_cases.count(),
            'historical_outcomes': self._get_historical_outcomes(similar_cases),
            'case_features': self._extract_case_features(case)
        }
    
    def _prepare_timeline_input_data(self, case):
        """Prepare input data for timeline estimation"""
        # Get case hearings
        hearings = Hearing.objects.filter(case=case)
        
        # Get case documents
        documents = Document.objects.filter(case=case)
        
        return {
            'case_id': case.id,
            'case_type': case.case_type.name,
            'court': case.court.name,
            'case_status': case.status,
            'case_age_days': (timezone.now() - case.created_at).days,
            'hearing_count': hearings.count(),
            'document_count': documents.count(),
            'average_hearing_interval': self._calculate_average_hearing_interval(hearings),
            'case_complexity_score': self._calculate_complexity_score(case),
            'court_workload': self._get_court_workload(case.court)
        }
    
    def _perform_complexity_analysis(self, input_data):
        """Perform complexity analysis (mock AI processing)"""
        # Mock AI analysis - in real implementation, this would call an AI model
        complexity_score = 0.0
        
        # Calculate complexity based on various factors
        if input_data['document_count'] > 10:
            complexity_score += 0.3
        if input_data['hearing_count'] > 5:
            complexity_score += 0.2
        if input_data['plaintiff_case_history'] > 5:
            complexity_score += 0.1
        if input_data['defendant_case_history'] > 5:
            complexity_score += 0.1
        if input_data['case_age_days'] > 365:
            complexity_score += 0.2
        if 'confidential' in input_data.get('case_description', '').lower():
            complexity_score += 0.1
        
        complexity_level = 'low'
        if complexity_score > 0.7:
            complexity_level = 'high'
        elif complexity_score > 0.4:
            complexity_level = 'medium'
        
        return {
            'complexity_score': round(complexity_score, 3),
            'complexity_level': complexity_level,
            'factors': {
                'document_count': input_data['document_count'],
                'hearing_count': input_data['hearing_count'],
                'case_age': input_data['case_age_days'],
                'party_history': input_data['plaintiff_case_history'] + input_data['defendant_case_history']
            },
            'confidence': 0.85,
            'processing_time': 0.5
        }
    
    def _perform_risk_analysis(self, input_data):
        """Perform risk analysis (mock AI processing)"""
        # Mock AI analysis
        risk_score = 0.0
        risk_factors = []
        
        # Calculate risk based on various factors
        if input_data['case_age_days'] > 730:  # More than 2 years
            risk_score += 0.3
            risk_factors.append('Case age > 2 years')
        
        if input_data['hearing_delays'] > 2:
            risk_score += 0.2
            risk_factors.append('Multiple hearing delays')
        
        if input_data['has_confidential_documents']:
            risk_score += 0.2
            risk_factors.append('Confidential documents present')
        
        if input_data['has_urgent_documents']:
            risk_score += 0.15
            risk_factors.append('Urgent documents present')
        
        risk_level = 'low'
        if risk_score > 0.6:
            risk_level = 'high'
        elif risk_score > 0.3:
            risk_level = 'medium'
        
        return {
            'risk_score': round(risk_score, 3),
            'risk_level': risk_level,
            'risk_factors': risk_factors,
            'mitigation_suggestions': self._get_risk_mitigation_suggestions(risk_factors),
            'confidence': 0.82,
            'processing_time': 0.4
        }
    
    def _perform_similarity_analysis(self, input_data, limit):
        """Perform similarity analysis (mock AI processing)"""
        # Mock AI analysis - find similar cases
        similar_cases = Case.objects.filter(
            case_type__name=input_data['case_type'],
            court__name=input_data['court']
        ).exclude(id=input_data['case_id'])[:limit]
        
        similar_cases_data = []
        for similar_case in similar_cases:
            similarity_score = 0.8  # Mock similarity score
            similar_cases_data.append({
                'case_id': similar_case.id,
                'case_number': similar_case.case_number,
                'title': similar_case.title,
                'similarity_score': similarity_score,
                'outcome': similar_case.status,
                'duration_days': (similar_case.closed_at - similar_case.created_at).days if similar_case.closed_at else None
            })
        
        return {
            'similar_cases': similar_cases_data,
            'total_found': len(similar_cases_data),
            'confidence': 0.78,
            'processing_time': 0.6
        }
    
    def _perform_outcome_prediction(self, input_data):
        """Perform outcome prediction (mock AI processing)"""
        # Mock AI prediction
        outcomes = ['resolved', 'dismissed', 'appealed', 'settled']
        predicted_outcome = 'resolved'  # Mock prediction
        confidence = 0.75
        
        # Calculate probability distribution
        outcome_probabilities = {
            'resolved': 0.45,
            'dismissed': 0.25,
            'appealed': 0.20,
            'settled': 0.10
        }
        
        return {
            'predicted_outcome': predicted_outcome,
            'confidence': confidence,
            'outcome_probabilities': outcome_probabilities,
            'factors_influencing_outcome': [
                'Case type complexity',
                'Party history',
                'Document volume',
                'Court workload'
            ],
            'processing_time': 0.8
        }
    
    def _perform_timeline_estimation(self, input_data):
        """Perform timeline estimation (mock AI processing)"""
        # Mock AI estimation
        estimated_duration_days = 180  # Mock estimation
        confidence = 0.70
        
        # Calculate timeline components
        timeline_breakdown = {
            'document_processing': 30,
            'hearings': 90,
            'deliberation': 45,
            'decision_writing': 15
        }
        
        return {
            'estimated_duration_days': estimated_duration_days,
            'estimated_completion_date': (timezone.now() + timedelta(days=estimated_duration_days)).isoformat(),
            'confidence': confidence,
            'timeline_breakdown': timeline_breakdown,
            'risk_factors': [
                'Court workload',
                'Case complexity',
                'Party cooperation'
            ],
            'processing_time': 0.6
        }
    
    def _generate_recommendations(self, case, complexity_analysis, risk_analysis, outcome_prediction, timeline_estimation):
        """Generate AI recommendations based on analysis"""
        recommendations = []
        
        # Complexity-based recommendations
        if complexity_analysis.get('complexity_level') == 'high':
            recommendations.append({
                'type': 'case_assignment',
                'title': 'Assign Senior Judge',
                'description': 'High complexity case requires experienced judge',
                'priority': 'high',
                'confidence': 0.85,
                'reasoning': 'Case complexity score indicates need for senior judicial expertise'
            })
        
        # Risk-based recommendations
        if risk_analysis.get('risk_level') == 'high':
            recommendations.append({
                'type': 'risk_mitigation',
                'title': 'Implement Risk Mitigation Plan',
                'description': 'High-risk case requires proactive risk management',
                'priority': 'critical',
                'confidence': 0.90,
                'reasoning': 'Multiple risk factors identified require immediate attention'
            })
        
        # Timeline-based recommendations
        if timeline_estimation.get('estimated_duration_days', 0) > 365:
            recommendations.append({
                'type': 'process_optimization',
                'title': 'Expedite Case Processing',
                'description': 'Long estimated timeline suggests need for process optimization',
                'priority': 'medium',
                'confidence': 0.75,
                'reasoning': 'Estimated duration exceeds typical case timeline'
            })
        
        return {
            'recommendations': recommendations,
            'total_recommendations': len(recommendations),
            'priority_distribution': self._get_priority_distribution(recommendations)
        }
    
    def _get_complexity_indicators(self, case):
        """Get complexity indicators for a case"""
        return {
            'multiple_parties': case.plaintiff.count(',') > 0 or case.defendant.count(',') > 0,
            'complex_legal_issues': len(case.description) > 500,
            'multiple_venues': False,  # Would need to be determined from case data
            'interim_applications': Hearing.objects.filter(case=case, hearing_type__name__icontains='interim').count()
        }
    
    def _extract_case_features(self, case):
        """Extract features from case for AI analysis"""
        return {
            'case_type': case.case_type.name,
            'court_level': case.court.court_level,
            'case_age': (timezone.now() - case.created_at).days,
            'document_count': Document.objects.filter(case=case).count(),
            'hearing_count': Hearing.objects.filter(case=case).count()
        }
    
    def _get_historical_outcomes(self, similar_cases):
        """Get historical outcomes for similar cases"""
        outcomes = similar_cases.values('status').annotate(count=Count('id'))
        return {outcome['status']: outcome['count'] for outcome in outcomes}
    
    def _calculate_average_hearing_interval(self, hearings):
        """Calculate average interval between hearings"""
        if hearings.count() < 2:
            return 30  # Default 30 days
        
        sorted_hearings = hearings.order_by('scheduled_start_time')
        intervals = []
        
        for i in range(1, len(sorted_hearings)):
            interval = (sorted_hearings[i].scheduled_start_time - sorted_hearings[i-1].scheduled_start_time).days
            intervals.append(interval)
        
        return sum(intervals) / len(intervals) if intervals else 30
    
    def _calculate_complexity_score(self, case):
        """Calculate complexity score for a case"""
        score = 0.0
        
        # Document complexity
        doc_count = Document.objects.filter(case=case).count()
        if doc_count > 10:
            score += 0.3
        elif doc_count > 5:
            score += 0.2
        
        # Hearing complexity
        hearing_count = Hearing.objects.filter(case=case).count()
        if hearing_count > 5:
            score += 0.3
        elif hearing_count > 2:
            score += 0.2
        
        # Case age complexity
        case_age = (timezone.now() - case.created_at).days
        if case_age > 365:
            score += 0.2
        elif case_age > 180:
            score += 0.1
        
        return min(score, 1.0)
    
    def _get_court_workload(self, court):
        """Get current court workload"""
        active_cases = Case.objects.filter(court=court, status__in=['filed', 'in_progress']).count()
        pending_hearings = Hearing.objects.filter(court=court, status='scheduled').count()
        
        return {
            'active_cases': active_cases,
            'pending_hearings': pending_hearings,
            'workload_level': 'high' if active_cases > 100 else 'medium' if active_cases > 50 else 'low'
        }
    
    def _get_risk_mitigation_suggestions(self, risk_factors):
        """Get risk mitigation suggestions"""
        suggestions = []
        
        for factor in risk_factors:
            if 'Case age' in factor:
                suggestions.append('Implement case prioritization and expedited processing')
            elif 'hearing delays' in factor:
                suggestions.append('Review scheduling procedures and reduce adjournments')
            elif 'Confidential documents' in factor:
                suggestions.append('Implement enhanced security protocols')
            elif 'Urgent documents' in factor:
                suggestions.append('Establish urgent document processing workflow')
        
        return suggestions
    
    def _get_priority_distribution(self, recommendations):
        """Get priority distribution of recommendations"""
        priorities = {}
        for rec in recommendations:
            priority = rec.get('priority', 'medium')
            priorities[priority] = priorities.get(priority, 0) + 1
        return priorities
